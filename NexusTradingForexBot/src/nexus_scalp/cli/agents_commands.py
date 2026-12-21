"""`nexus agents ...` — trading-floor CLI (daily learning / floor runs).

Commands
--------
nexus agents daily-review     run the daily learning/self-improvement loop on
                              real DB outcomes (computes win rate, expectancy,
                              PF, max DD, repeating mistakes; writes lessons)
nexus agents run-floor        one full scanner->analyst->risk->executor pass
nexus agents status           gateway + table status (honest states)

Also runnable without the shim: python -m nexus_scalp.cli.agents_commands <cmd>
"""

from __future__ import annotations

import json

import typer

agents_app = typer.Typer(help="Trading-floor agents (6-agent MT5 floor).", add_completion=False)


@agents_app.command("daily-review")
def daily_review() -> None:
    """Daily learning loop over real recorded outcomes (DB only)."""
    from nexus_scalp.agents.learning import daily_review

    result = daily_review()
    typer.echo(json.dumps(result, indent=2, default=str))


@agents_app.command("run-floor")
def run_floor(
    execute: bool = typer.Option(True, help="Allow paper execution of PASS-approved setups."),
) -> None:
    """One full floor pass: scanner -> analyst -> risk -> executor(paper) -> monitor."""
    from nexus_scalp.agents.orchestrator import TradingFloor

    floor = TradingFloor()
    out = floor.run_pass(execute=execute)
    typer.echo(json.dumps(out, indent=2, default=str))


@agents_app.command("status")
def status() -> None:
    """Gateway + trading-floor DB status (explicit honest states)."""
    from nexus_scalp.agents.orchestrator import TradingFloor

    floor = TradingFloor()
    st = floor.gateway.status
    tables = {}
    for t in (
        "tf_opportunities",
        "tf_setups",
        "tf_research",
        "tf_risk_decisions",
        "tf_orders",
        "tf_fills",
        "tf_positions",
        "tf_equity",
        "tf_lessons",
        "tf_daily_reviews",
        "tf_events",
    ):
        tables[t] = floor.store.query(f"SELECT COUNT(*) AS n FROM {t}")[0]["n"]
    typer.echo(
        json.dumps(
            {
                "gateway": st.as_dict(),
                "db_path": str(floor.store.path),
                "table_rows": tables,
                "live_arming_enabled": False,
            },
            indent=2,
            default=str,
        )
    )


def main(argv: list[str] | None = None) -> None:
    import argparse

    ap = argparse.ArgumentParser(prog="nexus agents")
    ap.add_argument("command", choices=["daily-review", "run-floor", "status"])
    ap.add_argument("--no-execute", action="store_true")
    args = ap.parse_args(argv)
    if args.command == "daily-review":
        daily_review()
    elif args.command == "run-floor":
        run_floor(execute=not args.no_execute)
    else:
        status()


if __name__ == "__main__":
    main()
