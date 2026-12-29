"""Copy a consistent SQLite snapshot to an empty PostgreSQL database."""
import argparse
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import tempfile

from database import Connection, connect, initialize, snapshot


def transfer(source, backup):
    if not os.getenv("DATABASE_URL", "").strip():
        raise ValueError("Set DATABASE_URL to an empty PostgreSQL target.")
    snapshot(source, backup)
    with tempfile.TemporaryDirectory() as folder, closing(sqlite3.connect(str(Path(folder)/"copy.db"))) as raw:
        with closing(sqlite3.connect(backup)) as original:
            original.backup(raw)
        local = Connection(raw, False)
        initialize(local)
        fields = "name,salt,digest,interests,display_name,bio,avatar,theme,photo,onboarded,login_name,work_factor"
        with connect(None) as dest:
            if not dest.postgres:
                raise ValueError("PostgreSQL required")
            initialize(dest)
            dest.execute("LOCK TABLE users, saves, sessions, conversations, turns IN ACCESS EXCLUSIVE MODE")
            if any(dest.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone()
                   for table in ("users", "saves", "sessions")):
                raise ValueError("Destination must be empty. No records imported.")
            for table, cols in (("users", fields), ("saves", "name,paper"), ("conversations","id,owner,title,created"), ("turns","id,chat,asked,answered,question,result,style")):
                marks = ",".join("?" for _ in cols.split(","))
                rows = local.execute(f"SELECT {cols} FROM {table}")
                count = 0
                for row in rows:
                    if table == "saves" and not 0 <= row[1] < 16980:
                        raise ValueError("Invalid paper ID")
                    dest.execute(f"INSERT INTO {table} ({cols}) VALUES ({marks})", row)
                    count += 1
                if dest.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] != count:
                    raise ValueError("Count mismatch. Rolling back.")
                print("Checked", count, table)
    print("Committed. Sign in again on the new server.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path("profiles.db"))
    parser.add_argument("--backup", type=Path, required=True)
    parser.add_argument("--apply", action="store_true", required=True)
    args = parser.parse_args()
    transfer(args.source, args.backup)
