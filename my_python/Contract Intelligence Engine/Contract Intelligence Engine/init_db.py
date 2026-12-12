"""STEP 4 - Run once:  python init_db.py   (creates the database and all tables)."""
from pathlib import Path
import mysql.connector
from config import MYSQL_CONFIG


def main():
    cfg = dict(MYSQL_CONFIG)
    db_name = cfg.pop("database")
    conn = mysql.connector.connect(**cfg)
    cur = conn.cursor()
    cur.execute(
        f"CREATE DATABASE IF NOT EXISTS `{db_name}` "
        "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
    )
    cur.execute(f"USE `{db_name}`")
    schema = (Path(__file__).parent / "database" / "schema.sql").read_text(encoding="utf-8")
    for stmt in schema.split(";"):
        if stmt.strip():
            cur.execute(stmt)
    conn.commit()
    cur.close()
    conn.close()
    print(f"[OK] Database '{db_name}' and tables are ready.")


if __name__ == "__main__":
    main()
