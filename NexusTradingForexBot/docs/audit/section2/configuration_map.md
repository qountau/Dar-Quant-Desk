# Section 02 — Configuration Map (MT5 connection, adapter & broker discovery)

Everything the audited surface reads from configuration/environment. Secrets
are referenced by STORE NAME ONLY — never copied into this document (standing
rule: no credentials in chat, docs or logs).

## Connection / terminal

| Setting | Source | Default | Consumed by | Effect |
|---------|--------|---------|-------------|--------|
| `mt5.account` | YAML `execution.mt5` / SettingsService | `None` | `DirectMT5Adapter.connect()` | Account login; mismatch with the attached terminal FAILS the connect (account-safety fail-safe) |
| `mt5.password` | secret store reference | — | `connect()` | Never logged; never stored in snapshots |
| `mt5.server` | YAML | `None` | `connect()` | Server name; captured into `MT5ConnectionState` identity |
| `mt5.timeout_ms` | YAML | `5000` | `connect()` | Per-attempt IPC timeout |
| `mt5.retries` | YAML | `3` | `connect()` | BUG-130 bounded reconnect attempts with backoff |

## MCP transport (read-only; NOT wired into the execution boot — see defects D6)

| Setting | Source | Default | Consumed by | Effect |
|---------|--------|---------|-------------|--------|
| `mt5_mcp.enabled` | YAML (`MT5MCPConfig`) | `false` | explicit callers only | Opt-in marker; enabling does NOT change the active transport |
| `mt5_mcp.url` | YAML / `NSE_MT5_MCP_URL` env / repo `.env` | bridge fallback | `MCPMT5Adapter` | MCP endpoint base URL |
| `mt5_mcp.timeout_s` | YAML | `60.0` | `MCPMT5Adapter` | Per-call HTTP timeout |
| `mt5_mcp.read_only` | YAML | `true` (hard contract) | schema visibility | The MCP transport NEVER issues trade_* tools |

## Remote gateway transport (Linux/remote path)

| Setting | Source | Default | Consumed by | Effect |
|---------|--------|---------|-------------|--------|
| gateway URL | explicit arg → `NSE_GATEWAY_URL` → secret store `gateway_url` → demo default (only under `NSE_GATEWAY_ALLOW_DEFAULTS=1`) | — | `RemoteMT5GatewayAdapter`, `gateway/server` | Bridge endpoint (MT5-PARITY T4: no silent default credentials) |
| gateway API key/secret | explicit args → `NSE_GATEWAY_API_KEY`/`NSE_GATEWAY_SECRET` → secret store `gateway_api_key`/`gateway_secret` → demo defaults (gated) | — | HMAC request signing (client) / verification (server) | `X-NSE-API-KEY`/`X-NSE-TIMESTAMP`/`X-NSE-SIGNATURE` |
| `NSE_GATEWAY_ALLOW_DEFAULTS` | env | unset | client+server | Explicit demo opt-in for well-known defaults; refuses when live trading not allowed |

## Broker timebase (time conversion)

| Setting | Source | Default | Consumed by | Effect |
|---------|--------|---------|-------------|--------|
| `NSE_BROKER_SERVER_UTC_OFFSET_MINUTES` | env (validated int 0..1440; invalid → default + one WARNING) | `180` | `providers.get_broker_server_utc_offset_minutes()` | Broker-epoch ↔ UTC conversion both directions (BUG-188); read on EVERY accessor call |
| stream auto-detection | live tick/bar stream | — | `_BrokerOffsetAutoDetector` | Adopts offset after 3 agreeing advancing observations (DST transitions); a stale stream proves nothing and is never adopted; explicit env always wins |

## Discovery / scanner

| Setting | Source | Default | Consumed by | Effect |
|---------|--------|---------|-------------|--------|
| `execution.enabled_symbols` | YAML | `[]` = no restriction | `multi_symbol.owner_universe` → `build_scanner` | EXPLICIT OPERATOR SCOPE applied LOUDLY in discovery (OPERATOR_RESTRICTED + WARN); never an asset-class filter |
| `multi_symbol.max_instruments` | YAML | `512` | `build_scanner` | Hard universe cap |
| `NEXUS_SCANNER_REGISTRY` | env | `artifacts/scanner_registry.json` | `build_scanner` | Registry persistence path |
| spread caps / `stale_after_sec` | `MultiInstrumentScanner` args | `{"XAU": 25.0, "FX": 8.0}` / `5.0` | scanner eligibility | Per-class spread caps; tick staleness gate (MARKET_CLOSED-class evidence) |

## Snapshot provenance contract (no configuration — always on)

Every typed snapshot carries `source` ∈ {`BROKER_NATIVE`, `FALLBACK_ESTIMATE`,
`UNAVAILABLE`} + `captured_at` + optional `error_state`. Unavailable fields are
`None`/absent, never fabricated. `tick_stale` (>30 s since broker tick) marks
old-but-present market data (market-closed evidence) separately from
unavailable data.
