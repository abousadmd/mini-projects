"""Store and summarize expenses in a local MySQL database."""

import argparse
import csv
import re
import os
from contextlib import closing
from calendar import monthrange
from datetime import date
from decimal import Decimal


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
        if parsed.year >= 1000 and parsed.isoformat() == value:
            return value
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("use a valid date in YYYY-MM-DD format (years 1000–9999)")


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


def month_bounds(month):
    year, number = map(int, month.split("-"))
    return (date(year, number, 1), date(year, number, monthrange(year, number)[1]))


def spreadsheet_category(label):
    # A category is user input, so prevent spreadsheet formula evaluation.
    if label.startswith(("=", "+", "-", "@", "\t", "\r", "\n", "＝", "＋", "－", "＠")):
        return "'" + label
    return label


def export_csv(rows, output):
    # Refuse to overwrite an existing file. BOM helps Excel recognize UTF-8.
    with open(output, "x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("date", "category", "amount"))
        for day, label, amount in rows:
            writer.writerow((day, spreadsheet_category(label), display_amount(amount)))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    add = commands.add_parser("add", help="record an expense")
    add.add_argument("amount", type=cents)
    add.add_argument("category", type=category_name)
    add.add_argument("--date", type=iso_date, default=date.today().isoformat())
    for name in ("list", "summary"):
        command = commands.add_parser(name)
        command.add_argument("--month", type=iso_month)
    export = commands.add_parser("export", help="save expenses as a new CSV file")
    export.add_argument("--month", type=iso_month)
    export.add_argument("--output", required=True)
    args = parser.parse_args(argv)

    try:
        import mysql.connector
    except ImportError:
        parser.exit(1, "Install the MySQL driver with python -m pip install -r requirements.txt.\n")

    user = os.getenv("EXPENSE_DB_USER")
    database = os.getenv("EXPENSE_DB_NAME")
    if not user or not database:
        parser.exit(1, "Set EXPENSE_DB_USER and EXPENSE_DB_NAME before running the tracker.\n")
    socket = os.getenv("EXPENSE_DB_SOCKET")
    try:
        port = int(os.getenv("EXPENSE_DB_PORT", "3306"))
        if not 1 <= port <= 65535:
            raise ValueError
    except ValueError:
        parser.exit(1, "EXPENSE_DB_PORT must be between 1 and 65535.\n")
    transport = {"unix_socket": socket} if socket else {"host": "127.0.0.1", "port": port}
    try:
        with closing(mysql.connector.connect(
            database=database,
            user=user,
            password=os.getenv("EXPENSE_DB_PASSWORD", ""),
            charset="utf8mb4",
            use_pure=True,
            connection_timeout=4,
            **transport,
        )) as db, closing(db.cursor()) as cursor:
            cursor.execute(
                "CREATE TABLE IF NOT EXISTS expenses ("
                "id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY, "
                "spent_on DATE NOT NULL, "
                "category VARCHAR(40) COLLATE utf8mb4_0900_bin NOT NULL, "
                "amount BIGINT NOT NULL CHECK (amount > 0), "
                "INDEX expenses_by_date (spent_on)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"
            )
            if args.command == "add":
                cursor.execute(
                    "INSERT INTO expenses (spent_on, category, amount) VALUES (%s, %s, %s)",
                    (args.date, args.category, args.amount),
                )
                db.commit()
                print(f"Saved {display_amount(args.amount)} under {args.category}")
                return 0

            where, params = (
                (" WHERE spent_on BETWEEN %s AND %s", month_bounds(args.month))
                if args.month else ("", ())
            )
            if args.command in ("list", "export"):
                cursor.execute(
                    "SELECT spent_on, category, amount FROM expenses"
                    + where + " ORDER BY spent_on DESC, id DESC", params
                )
                rows = cursor.fetchall()
                if args.command == "export":
                    try:
                        export_csv(rows, args.output)
                    except FileExistsError:
                        parser.exit(1, "Output file already exists; choose a new name.\n")
                    except (OSError, UnicodeError):
                        parser.exit(1, "Could not finish CSV export. Check the output path and permissions.\n")
                    print(f"Exported {len(rows)} expenses.")
                    return 0
                for day, label, amount in rows:
                    print(f"{day} | {label} | {display_amount(amount)}")
            else:
                cursor.execute(
                    "SELECT category, SUM(amount) FROM expenses"
                    + where + " GROUP BY category ORDER BY category", params
                )
                rows = [(label, int(amount)) for label, amount in cursor.fetchall()]
                for label, amount in rows:
                    print(f"{label}: {display_amount(amount)}")
                print(f"Total: {display_amount(sum(amount for _, amount in rows))}")
            if not rows:
                print("No expenses found.")
            return 0
    except mysql.connector.Error as exc:
        parser.exit(1, f"MySQL operation failed (error {exc.errno}). Check local connection settings and permissions.\n")


if __name__ == "__main__":
    raise SystemExit(main())
