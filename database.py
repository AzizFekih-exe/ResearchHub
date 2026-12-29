"""Small DB-API compatibility layer: SQLite in development, PostgreSQL in hosting."""
import os
import sqlite3
from contextlib import contextmanager, closing
from pathlib import Path
import hashlib
from urllib.parse import urlsplit

class Connection:
    def __init__(self, raw, postgres):
        self.raw, self.postgres = raw, postgres
    def execute(self, sql, params=()):
        return self.raw.execute(sql.replace("?", "%s") if self.postgres else sql, params)

@contextmanager
def connect(path):
    url = os.environ.get("DATABASE_URL", "").strip()
    if url:
        import psycopg
        if url.startswith("postgres://"):
            url = "postgresql://" + url[len("postgres://"):]
        if urlsplit(url).scheme != "postgresql":
            raise ValueError("DATABASE_URL must be a PostgreSQL URL")
        if os.getenv("APP_ENV") == "production":
            params = psycopg.conninfo.conninfo_to_dict(url)
            if params.get("sslmode") != "verify-full" or not params.get("host"):
                raise ValueError("Production requires a database host and sslmode=verify-full")
        raw = psycopg.connect(url, connect_timeout=10)
        postgres = True
    else:
        if os.environ.get("APP_ENV") == "production":
            raise RuntimeError("Production requires DATABASE_URL")
        raw = sqlite3.connect(path, timeout=15)
        raw.execute("PRAGMA foreign_keys=ON")
        postgres = False
    try:
        with raw:
            yield Connection(raw, postgres)
    finally:
        raw.close()

def integrity_error(exc):
    if isinstance(exc, sqlite3.IntegrityError):
        return True
    if os.environ.get("DATABASE_URL"):
        import psycopg
        return isinstance(exc, psycopg.errors.UniqueViolation)
    return False

def initialize(db):
    binary = "BYTEA" if db.postgres else "BLOB"
    db.execute(f"CREATE TABLE IF NOT EXISTS users(name TEXT PRIMARY KEY, salt {binary} NOT NULL, digest {binary} NOT NULL, interests TEXT DEFAULT '', display_name TEXT DEFAULT '', bio TEXT DEFAULT '', avatar TEXT DEFAULT 'book', theme TEXT DEFAULT 'system')")
    db.execute("CREATE TABLE IF NOT EXISTS saves(name TEXT REFERENCES users(name), paper INTEGER, PRIMARY KEY(name,paper))")
    db.execute("CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, name TEXT REFERENCES users(name), expires DOUBLE PRECISION)")
    # Preserve existing local user data while adding optional profile fields.
    columns = {"login_name":"NULL", "work_factor":"'1'", "display_name":"''", "bio":"''", "avatar":"'book'", "theme":"'system'", "photo":"''", "onboarded":"'1'"}
    if db.postgres:
        for col, default in columns.items():
            db.execute(f"ALTER TABLE users ADD COLUMN IF NOT EXISTS {col} TEXT DEFAULT {default}")
    else:
        existing = {r[1] for r in db.execute("PRAGMA table_info(users)")}
        for col, default in columns.items():
            if col not in existing:
                db.execute(f"ALTER TABLE users ADD COLUMN {col} TEXT DEFAULT {default}")
    db.execute("CREATE INDEX IF NOT EXISTS sessions_expires ON sessions(expires)")
    db.execute("UPDATE users SET login_name=name WHERE login_name IS NULL")
    db.execute("CREATE UNIQUE INDEX IF NOT EXISTS users_login ON users(login_name)")
    db.execute("CREATE INDEX IF NOT EXISTS session_owner ON sessions(name)")

    db.execute("CREATE TABLE IF NOT EXISTS conversations(id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES users(name) ON DELETE CASCADE, title TEXT NOT NULL, created DOUBLE PRECISION NOT NULL)")
    db.execute("CREATE INDEX IF NOT EXISTS chats_owner ON conversations(owner,created)")
    db.execute("CREATE TABLE IF NOT EXISTS turns(id TEXT PRIMARY KEY, chat TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE, asked DOUBLE PRECISION NOT NULL, answered DOUBLE PRECISION NOT NULL, question TEXT NOT NULL, result TEXT NOT NULL, style TEXT NOT NULL)")
    db.execute("CREATE INDEX IF NOT EXISTS turns_chat ON turns(chat,asked)")
    # Upgrade pre-1.5 cookie storage without signing existing browsers out.
    for (token,) in db.execute("SELECT token FROM sessions WHERE length(token)=43").fetchall():
        db.execute("UPDATE sessions SET token=? WHERE token=?",
                   (hashlib.sha256(token.encode()).hexdigest(), token))


def snapshot(source, target):
    uri = Path(source).resolve(strict=True).as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as original:
        Path(target).touch(exist_ok=False, mode=0o600)
        with closing(sqlite3.connect(target)) as backup:
            original.backup(backup)
            if backup.execute("PRAGMA integrity_check").fetchone() != ("ok",):
                raise RuntimeError("Backup failed integrity check")


def backup_before_upgrade(path):
    if os.getenv("DATABASE_URL") or not Path(path).is_file():
        return
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro", uri=True)) as db:
        cols = {row[1] for row in db.execute("PRAGMA table_info(users)")}
    if cols and not {"login_name", "work_factor"} <= cols:
        snapshot(path, f"{path}.pre15-{os.urandom(5).hex()}.db")

def erase_account(db, owner):
    """Caller owns the transaction. Chat foreign keys cascade down to turns."""
    db.execute("DELETE FROM sessions WHERE name=?", (owner,))
    db.execute("DELETE FROM saves WHERE name=?", (owner,))
    db.execute("DELETE FROM users WHERE name=?", (owner,))
