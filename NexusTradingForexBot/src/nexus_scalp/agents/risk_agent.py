"""AGENT 4 — Risk Manager (deterministic safety gate, NO LLM).

Pure Python rules against the approved mandate
(configs/dar_quant_desk_mandate.yaml + its numeric risk limits):

  risk_per_trade_equity_pct             0.25
  maximum_daily_loss_equity_pct         1.0
  maximum_overall_drawdown_equity_pct   5.0
  maximum_effective_portfolio_leverage  2.0
  maximum_simultaneous_positions        3
  maximum_entries_per_instrument_per_eat_day  2
  (plus aggregate open-risk 0.75%, spread threshold, R:R minimum,
   news blackout, cooldown — every rule emits numeric evidence)

Every decision is persisted to tf_risk_decisions with per-rule PASS/REJECT.
Bad setups MUST be blocked and visible as REJECTED with the failing rule.
"""

from __future__ import annotations

import json
import math
from typing import Any

from nexus_scalp.agents import ta
from nexus_scalp.agents.contracts import (
    SOURCE_DB_RECORDED,
    envelope,
    now_iso,
)

# mandate numbers (mirrored from configs/dar_quant_desk_mandate.yaml; the YAML
# is parsed when present — these are the fail-closed fallbacks)
MANDATE = {
    "risk_per_trade_pct": 0.25,
    "daily_loss_pct": 1.0,
    "max_drawdown_pct": 5.0,
    "max_leverage": 2.0,
    "max_positions": 3,
    "max_entries_per_instrument_per_eat_day": 2,
    "max_entries_per_eat_day": 6,
    "max_open_risk_pct": 0.75,
    "min_risk_reward": 1.2,
    "max_spread_pips": {"FX": 8.0, "XAU": 25.0},
}

# Rules whose NOT_VERIFIED state MUST block execution (audit item E/3): the
# verdict becomes BLOCKED_PENDING_VERIFICATION and the executor refuses, unless
# an explicit, logged owner override is passed to validate().
CRITICAL_RULES = {
    "account_equity",
    "spread_threshold",
    "position_size",
    "risk_reward",
    "max_positions",
    "daily_entries",
    "per_instrument_entries",
    "max_aggregate_open_risk",
    "daily_loss_limit",
    "max_drawdown",
    "news_blackout",
}


def load_mandate(config_path: str | None = None) -> dict[str, Any]:
    """Parse the real mandate YAML when available; fall back to MANDATE."""
    import os
    from pathlib import Path

    path = Path(
        config_path or os.environ.get("NEXUS_MANDATE_YAML", "configs/dar_quant_desk_mandate.yaml")
    )
    out = dict(MANDATE)
    if path.exists():
        try:
            import yaml

            doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            limits = {}
            for key in ("risk_limits", "limits", "mandate_limits"):
                if isinstance(doc.get(key), dict):
                    limits = doc[key]
                    break

            # also scan nested sections for the known numeric keys
            def walk(d):
                if isinstance(d, dict):
                    for k, v in d.items():
                        if isinstance(v, (int, float)):
                            limits.setdefault(k, v)
                        else:
                            walk(v)

            walk(doc)
            mapping = {
                "risk_per_trade_equity_pct": "risk_per_trade_pct",
                "maximum_daily_loss_equity_pct": "daily_loss_pct",
                "maximum_overall_drawdown_equity_pct": "max_drawdown_pct",
                "maximum_effective_portfolio_leverage": "max_leverage",
                "maximum_simultaneous_positions": "max_positions",
                "maximum_entries_per_instrument_per_eat_day": "max_entries_per_instrument_per_eat_day",
            }
            for src_key, dst_key in mapping.items():
                if src_key in limits:
                    out[dst_key] = float(limits[src_key])
        except Exception:
            pass  # fail-closed fallback stays MANDATE
    return out


class RiskManagerAgent:
    name = "risk"

    def __init__(self, gateway, store, research_agent=None, mandate: dict | None = None):
        self.gateway = gateway
        self.store = store
        self.research = research_agent
        self.mandate = mandate or load_mandate()

    # ---- POST /api/agents/risk/validate ---------------------------------
    def validate(self, setup: dict[str, Any], owner_override: bool = False) -> dict[str, Any]:
        rules: list[dict[str, Any]] = []

        def rule(name: str, verdict: str, evidence: Any):
            rules.append({"rule": name, "verdict": verdict, "evidence": evidence})

        sym = str(setup.get("symbol", ""))
        side = str(setup.get("side", "")).upper()
        entry = _f(setup.get("entry"))
        sl = _f(setup.get("sl"))
        tp = _f(setup.get("tp"))
        if not sym or side not in ("BUY", "SELL") or None in (entry, sl, tp):
            rule("setup_integrity", "REJECT", {"reason": "missing symbol/side/entry/sl/tp"})
            return self._finish(setup, rules, None, "REJECT")

        pip = ta.pip_size(sym)
        contract = ta.contract_size(sym)

        # account facts (real: MT5/paper snapshot; missing -> ACCOUNT_UNAVAILABLE)
        acct = self.gateway.account_snapshot() or {}
        equity = _f(acct.get("equity")) or _f(acct.get("balance"))
        balance = _f(acct.get("balance")) or equity
        account_ok = equity is not None and equity > 0
        rule(
            "account_equity",
            "PASS" if account_ok else "REJECT",
            {
                "equity": equity,
                "balance": balance,
                "note": None if account_ok else "no account snapshot (gateway down)",
            },
        )
        if not account_ok:
            return self._finish(setup, rules, None, "REJECT")

        # spread threshold (real tick when available)
        tick = self.gateway.tick(sym)
        max_spread = (
            self.mandate["max_spread_pips"]["XAU"]
            if "XAU" in sym.upper()
            else self.mandate["max_spread_pips"]["FX"]
        )
        if tick and tick.get("bid") and tick.get("ask"):
            spread_pips = (tick["ask"] - tick["bid"]) / ta.display_pip(sym)
            rule(
                "spread_threshold",
                "PASS" if spread_pips <= max_spread else "REJECT",
                {"spread_pips": round(spread_pips, 2), "max": max_spread},
            )
        else:
            rule(
                "spread_threshold",
                "NOT_VERIFIED",
                {"reason": "no live tick for spread — shown as ASSUMPTION elsewhere"},
            )

        # position sizing: min(risk budget, leverage budget), floored to 0.01
        risk_usd = equity * self.mandate["risk_per_trade_pct"] / 100.0
        stop_pips = abs(entry - sl) / pip
        loss_per_lot = stop_pips * contract * pip
        risk_lots = risk_usd / loss_per_lot if loss_per_lot > 0 else 0.0
        lev_lots = (self.mandate["max_leverage"] * equity) / contract
        lots = math.floor(min(risk_lots, lev_lots) * 100) / 100.0
        rule(
            "position_size",
            "PASS" if lots >= 0.01 else "REJECT",
            {
                "lots": lots,
                "risk_usd": round(risk_usd, 2),
                "stop_pips": round(stop_pips, 1),
                "risk_lots": round(risk_lots, 4),
                "leverage_lots": round(lev_lots, 4),
                "pip": pip,
                "contract": contract,
            },
        )

        # R:R minimum
        rr = abs(tp - entry) / abs(entry - sl) if entry != sl else 0.0
        rule(
            "risk_reward",
            "PASS" if rr >= self.mandate["min_risk_reward"] else "REJECT",
            {"rr": round(rr, 2), "min": self.mandate["min_risk_reward"]},
        )

        # exposure caps from DB (real recorded state)
        open_positions = self.gateway.positions()
        today = now_iso()[:10]
        orders_today = self.store.query(
            "SELECT COUNT(*) AS n FROM tf_orders WHERE ts_utc LIKE ? AND status!='REJECTED'",
            (today + "%",),
        )[0]["n"]
        per_symbol_today = self.store.query(
            "SELECT COUNT(*) AS n FROM tf_orders WHERE ts_utc LIKE ? AND symbol=?"
            " AND status!='REJECTED'",
            (today + "%", sym),
        )[0]["n"]
        rule(
            "max_positions",
            "PASS" if len(open_positions) < self.mandate["max_positions"] else "REJECT",
            {"open": len(open_positions), "max": self.mandate["max_positions"]},
        )
        rule(
            "daily_entries",
            "PASS" if orders_today < self.mandate["max_entries_per_eat_day"] else "REJECT",
            {"today": orders_today, "max": self.mandate["max_entries_per_eat_day"]},
        )
        rule(
            "per_instrument_entries",
            "PASS"
            if per_symbol_today < self.mandate["max_entries_per_instrument_per_eat_day"]
            else "REJECT",
            {
                "symbol_today": per_symbol_today,
                "max": self.mandate["max_entries_per_instrument_per_eat_day"],
            },
        )

        # aggregate open-risk cap (mandate 0.75% of equity): existing SL risk + this
        open_risk_usd = 0.0
        for f in self.store.query("SELECT * FROM tf_fills WHERE status='OPEN'"):
            fe, fsl = _f(f.get("price")), _f(f.get("sl"))
            fv = _f(f.get("volume")) or 0.0
            if fe is not None and fsl is not None:
                open_risk_usd += abs(fe - fsl) * ta.contract_size(f.get("symbol") or "") * fv
        total_risk = open_risk_usd + risk_usd
        cap_usd = equity * self.mandate["max_open_risk_pct"] / 100.0
        rule(
            "max_aggregate_open_risk",
            "PASS" if total_risk <= cap_usd else "REJECT",
            {
                "open_risk_usd": round(open_risk_usd, 2),
                "this_trade_risk_usd": round(risk_usd, 2),
                "total_usd": round(total_risk, 2),
                "cap_usd": round(cap_usd, 2),
                "cap_pct": self.mandate["max_open_risk_pct"],
            },
        )

        # daily loss / drawdown from equity journal (fail-closed when absent)
        eq_rows = self.store.query(
            "SELECT * FROM tf_equity WHERE ts_utc LIKE ? ORDER BY id ASC", (today + "%",)
        )
        if eq_rows:
            peak = max(r["equity"] for r in eq_rows)
            start = eq_rows[0]["equity"]
            last = eq_rows[-1]["equity"]
            daily_loss_pct = max(0.0, (start - last) / start * 100.0) if start else 0.0
            dd_pct = max(0.0, (peak - last) / peak * 100.0) if peak else 0.0
            rule(
                "daily_loss_limit",
                "PASS" if daily_loss_pct < self.mandate["daily_loss_pct"] else "REJECT",
                {"daily_loss_pct": round(daily_loss_pct, 3), "max": self.mandate["daily_loss_pct"]},
            )
            rule(
                "max_drawdown",
                "PASS" if dd_pct < self.mandate["max_drawdown_pct"] else "REJECT",
                {"drawdown_pct": round(dd_pct, 3), "max": self.mandate["max_drawdown_pct"]},
            )
        else:
            rule(
                "daily_loss_limit",
                "NOT_VERIFIED",
                {"reason": "no equity points recorded yet today"},
            )
            rule("max_drawdown", "NOT_VERIFIED", {"reason": "no equity history yet"})

        # news blackout (research agent owns the truth; None -> NOT_VERIFIED).
        # research agent absent is itself NOT_VERIFIED — never silently skipped.
        if self.research is not None:
            blackout = self.research.blackout_active()
            if blackout is None:
                rule(
                    "news_blackout",
                    "NOT_VERIFIED",
                    {"reason": "NEWS_NOT_INGESTED — cannot verify blackout window"},
                )
            else:
                rule(
                    "news_blackout",
                    "PASS" if not blackout else "REJECT",
                    {"high_impact_blackout": blackout},
                )
        else:
            rule(
                "news_blackout",
                "NOT_VERIFIED",
                {"reason": "research agent not wired — blackout unverifiable"},
            )

        notes: dict[str, Any] | None = None
        crit_nv = [
            r["rule"]
            for r in rules
            if r["rule"] in CRITICAL_RULES and r["verdict"] == "NOT_VERIFIED"
        ]
        if any(r["verdict"] == "REJECT" for r in rules):
            verdict = "REJECT"
        elif crit_nv and owner_override:
            verdict = "PASS_WITH_UNVERIFIED"
            notes = {
                "owner_override": True,
                "unverified_critical": crit_nv,
                "override_ts": now_iso(),
            }
            self.store.event(
                self.name,
                "owner_override",
                "OWNER_OVERRIDE",
                f"owner accepted unverified critical rules: {crit_nv}",
            )
        elif crit_nv:
            # CRITICAL rule(s) unverified -> executor must not act (audit item 3)
            verdict = "BLOCKED_PENDING_VERIFICATION"
            notes = {"unverified_critical": crit_nv}
        elif any(r["verdict"] == "NOT_VERIFIED" for r in rules):
            verdict = "PASS_WITH_UNVERIFIED"  # visible in UI; never a silent PASS
        else:
            verdict = "PASS"

        sizing = {
            "lots": lots,
            "risk_usd": round(risk_usd, 2),
            "stop_pips": round(stop_pips, 1),
            "rr": round(rr, 2),
            "leverage_cap_lots": round(lev_lots, 4),
        }
        return self._finish(setup, rules, sizing, verdict, notes)

    def _finish(self, setup, rules, sizing, verdict, notes=None) -> dict[str, Any]:
        decision_id = self.store.execute(
            "INSERT INTO tf_risk_decisions(ts_utc, setup_id, symbol, side, verdict,"
            " rules, sizing, notes, source) VALUES (?,?,?,?,?,?,?,?,?)",
            (
                now_iso(),
                setup.get("setup_id"),
                setup.get("symbol"),
                setup.get("side"),
                verdict,
                json.dumps(rules),
                json.dumps(sizing),
                json.dumps(notes) if notes else None,
                SOURCE_DB_RECORDED,
            ),
        )
        self.store.event(
            self.name,
            "validate_setup",
            verdict,
            f"{setup.get('symbol')} {setup.get('side')}",
            {"decision_id": decision_id},
        )
        out = envelope(
            {
                "decision_id": decision_id,
                "verdict": verdict,
                "symbol": setup.get("symbol"),
                "side": setup.get("side"),
                "rules": rules,
                "sizing": sizing,
                "notes": notes,
                "mandate": {k: v for k, v in self.mandate.items() if k != "max_spread_pips"},
            },
            source=SOURCE_DB_RECORDED,
        )
        return out

    # ---- GET /api/agents/risk/checks ------------------------------------
    def checks(self) -> dict[str, Any]:
        recent = self.store.query("SELECT * FROM tf_risk_decisions ORDER BY id DESC LIMIT 20")
        rows = []
        for r in recent:
            rows.append(
                {
                    "decision_id": r["id"],
                    "ts_utc": r["ts_utc"],
                    "symbol": r["symbol"],
                    "side": r["side"],
                    "verdict": r["verdict"],
                    "rules": json.loads(r["rules"] or "[]"),
                    "sizing": json.loads(r["sizing"] or "null"),
                }
            )
        return envelope(
            {
                "checks": rows,
                "mandate": self.mandate,
                "engine_mode": "PAPER/SHADOW (live_arming_enabled=false)",
            },
            source=SOURCE_DB_RECORDED,
        )


def _f(v: Any) -> float | None:
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None
