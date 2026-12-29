"""Local operator utility. Uses the same database configuration as FastAPI."""
import argparse
import os
from database import connect, erase_account, initialize, backup_before_upgrade

def main():
    parser = argparse.ArgumentParser()
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("list")
    actions.add_parser("delete").add_argument("login")
    args = parser.parse_args()
    path = os.getenv("SQLITE_PATH","profiles.db")
    backup_before_upgrade(path)
    with connect(path) as db:
        initialize(db)
        if args.action == "list":
            for login, in db.execute("SELECT login_name FROM users ORDER BY login_name"):
                print(login)
            return
        row = db.execute("SELECT name FROM users WHERE login_name=?", (args.login,)).fetchone()
        if not row:
            raise SystemExit("Account unavailable.")
        if input(f"Permanent deletion. Type DELETE {args.login} to confirm: ") != "DELETE "+args.login:
            raise SystemExit("Cancelled.")
        erase_account(db,row[0])
    print("Account deleted.")

if __name__ == "__main__":
    main()
