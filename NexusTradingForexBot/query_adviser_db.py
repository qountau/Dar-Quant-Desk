import sqlite3

targets = [
    ("artifacts/models.db", ["model_checkpoints", "model_load_history"]),
    ("artifacts/audit.db", ["training_runs", "model_comparisons"]),
]

for db, tables in targets:
    print("==", db)
    conn = sqlite3.connect(db)
    for t in tables:
        try:
            cols = [r[1] for r in conn.execute(f"PRAGMA table_info({t})")]
            rows = conn.execute(f"SELECT * FROM {t}").fetchall()
            print(f"{t}: cols={cols} rows={len(rows)}")
            for r in rows[:20]:
                print("   ", r)
        except Exception as e:
            print(f"{t}: ERR {e}")
    conn.close()
