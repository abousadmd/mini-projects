"""Store and summarize expenses in a local SQLite database."""

import argparse
import re
import sqlite3
from contextlib import closing
from datetime import date
from decimal import Decimal
from pathlib import Path


def cents(value):
    if not re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,2})?", value):
        raise argparse.ArgumentTypeError("enter a positive amount with up to two decimals")
    minor = int(Decimal(value) * 100)
    if minor < 1:
        raise argparse.ArgumentTypeError("amount must be greater than zero")
    return minor


def iso_date(value):
    try:
        parsed = date.fromisoformat(value)
        if parsed.isoformat() == value:
            return value
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("use a valid date in YYYY-MM-DD format")


def iso_month(value):
    iso_date(value + "-01")
    return value


def category_name(value):
    label = " ".join(value.split()).lower()
    if not label or len(label) > 40 or not label.isprintable():
        raise argparse.ArgumentTypeError("category must have 1–40 printable characters")
    return label


def display_amount(minor):
    return f"{minor // 100}.{minor % 100:02d}"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=Path("expenses.sqlite3"))
    commands = parser.add_subparsers(dest="command", required=True)
    add = commands.add_parser("add", help="record an expense")
    add.add_argument("amount", type=cents)
    add.add_argument("category", type=category_name)
    add.add_argument("--date", type=iso_date, default=date.today().isoformat())
    for name in ("list", "summary"):
        command = commands.add_parser(name)
        command.add_argument("--month", type=iso_month)
    args = parser.parse_args(argv)

    try:
        with closing(sqlite3.connect(args.db)) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS expenses ("
                "id INTEGER PRIMARY KEY, spent_on TEXT NOT NULL, "
                "category TEXT NOT NULL, amount INTEGER NOT NULL CHECK (amount > 0))"
            )
            if args.command == "add":
                db.execute(
                    "INSERT INTO expenses (spent_on, category, amount) VALUES (?, ?, ?)",
                    (args.date, args.category, args.amount),
                )
                db.commit()
                print(f"Saved {display_amount(args.amount)} under {args.category}")
                return 0

            where, params = (" WHERE substr(spent_on, 1, 7) = ?", (args.month,)) if args.month else ("", ())
            if args.command == "list":
                rows = db.execute(
                    "SELECT spent_on, category, amount FROM expenses"
                    + where + " ORDER BY spent_on DESC, id DESC", params
                ).fetchall()
                for day, label, amount in rows:
                    print(f"{day} | {label} | {display_amount(amount)}")
            else:
                rows = db.execute(
                    "SELECT category, SUM(amount) FROM expenses"
                    + where + " GROUP BY category ORDER BY category", params
                ).fetchall()
                for label, amount in rows:
                    print(f"{label}: {display_amount(amount)}")
                print(f"Total: {display_amount(sum(amount for _, amount in rows))}")
            if not rows:
                print("No expenses found.")
            return 0
    except sqlite3.Error as exc:
        parser.exit(1, f"Database error: {exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
