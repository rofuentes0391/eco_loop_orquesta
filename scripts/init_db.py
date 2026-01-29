from __future__ import annotations

import argparse
from pathlib import Path
import sqlite3


def main() -> None:
    parser = argparse.ArgumentParser(description="Inicializa la base de datos SQLite para eco_loop_orquesta.")
    parser.add_argument(
        "--db",
        default="data/ecoloop.db",
        help="Ruta al archivo .db (default: data/ecoloop.db)",
    )
    parser.add_argument(
        "--schema",
        default="src/ecoloop_orchestra/data/schema.sql",
        help="Ruta al schema.sql (default: src/ecoloop_orchestra/data/schema.sql)",
    )
    args = parser.parse_args()

    db_path = Path(args.db)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    schema_path = Path(args.schema)
    if not schema_path.exists():
        raise FileNotFoundError(f"No existe schema.sql en: {schema_path}")

    schema_sql = schema_path.read_text(encoding="utf-8")

    conn = sqlite3.connect(str(db_path))
    try:
        with conn:
            conn.executescript(schema_sql)
        print(f"[OK] DB inicializada en: {db_path}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
