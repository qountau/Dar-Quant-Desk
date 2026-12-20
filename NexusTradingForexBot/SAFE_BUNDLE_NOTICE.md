# Bundle notice — DEMO/PAPER monitor prototype only

This archive is **not a live trading product** and is not certified or ready to trade real money. It includes the existing Nexus source tree plus the Broker Fleet UI prototype and a read-only Windows MT5 connection monitor. The new bridge has no order placement/modification/close APIs; it cannot trade.

The Windows MT5 bridge, MetaTrader5 Python attachment, scheduled-task installer and MQL5 chart monitor have not been run/compiled on Windows in this workspace. The added DEMO broker-profile validator is static only: it does not connect to MT5, activate a profile, or authorize orders. No live-market profitability, trade frequency, slippage, broker scalping permission, or execution behavior has been proven. Existing doctor checks remain degraded pending real broker data/model setup.

Read `docs/SAFETY_AUDIT_DEMO_BRIDGE_2026-12-13.md` before use. Keep the system DEMO/PAPER only. Do not enable live execution based on this archive.
