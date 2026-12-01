"""Check the class MySQL login, and change the starting password (Cloud Bonus Guide, Stage 2).

    python scripts/check_cloud_db.py                    -> connects with the values in .env and runs SELECT USER(), DATABASE()
    python scripts/check_cloud_db.py --change-password  -> asks for a new password (typed, not shown) and runs ALTER USER USER() IDENTIFIED BY ..., the statement from the course guide (MySQL 8)

The password is never printed or written by this script. After changing it, put the new one in .env and
.streamlit/secrets.toml yourself (and later in the Streamlit app's Settings > Secrets).
"""
import argparse
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bidreview import db  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--change-password", action="store_true")
    a = ap.parse_args()
    eng = db.get_engine()
    if eng.dialect.name != "mysql":
        raise SystemExit("No DB_HOST found. Copy .env.example to .env and fill in the five values from the instructor's email.")
    with eng.connect() as c:
        user, database = c.exec_driver_sql("SELECT USER(), DATABASE()").fetchone()
        print(f"Connected. User: {user}  Database: {database}")
        tables = [r[0] for r in c.exec_driver_sql("SHOW TABLES").fetchall()]
        print(f"Tables in your database: {', '.join(tables) or 'none yet'}")
        if a.change_password:
            new = getpass.getpass("New password (no quotes or backslashes): ")
            if not new or any(ch in new for ch in "'\"\\") or new != getpass.getpass("Type it again: "):
                raise SystemExit("Not changed: empty, contains a quote or backslash, or the two entries differ.")
            c.exec_driver_sql("ALTER USER USER() IDENTIFIED BY %s", (new,))
            print("Password changed. Now update DB_PASSWORD in .env and .streamlit/secrets.toml.")
    eng.dispose()


if __name__ == "__main__":
    main()
