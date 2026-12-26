"""Local, read-only browser view for the expense tracker."""

import argparse
import os
from contextlib import closing
from datetime import date
from html import escape
from urllib.parse import parse_qs
from wsgiref.simple_server import make_server

from tracker import category_name, display_amount, iso_month, month_bounds

LIMIT = 200


class DataUnavailable(Exception):
    pass


def read_expenses(month, category):
    """Read an existing tracker table without creating or changing it."""
    try:
        import mysql.connector
    except ImportError:
        raise DataUnavailable("Install the MySQL connector first.") from None

    user = os.getenv("EXPENSE_DB_USER")
    database = os.getenv("EXPENSE_DB_NAME")
    if not user or not database:
        raise DataUnavailable("Set the database name and user before starting.")
    try:
        port = int(os.getenv("EXPENSE_DB_PORT", "3306"))
        if not 1 <= port <= 65535:
            raise ValueError
    except ValueError:
        raise DataUnavailable("Check the database port.") from None

    socket = os.getenv("EXPENSE_DB_SOCKET")
    transport = {"unix_socket": socket} if socket else {"host": "127.0.0.1", "port": port}
    query = "SELECT spent_on, category, amount FROM expenses WHERE spent_on BETWEEN %s AND %s"
    params = month_bounds(month)
    if category:
        query += " AND category = %s"
        params += (category,)
    query += " ORDER BY spent_on DESC, id DESC LIMIT %s"
    try:
        with closing(mysql.connector.connect(
            database=database, user=user,
            password=os.getenv("EXPENSE_DB_PASSWORD", ""),
            charset="utf8mb4", use_pure=True, connection_timeout=4,
            **transport,
        )) as db, closing(db.cursor()) as cursor:
            cursor.execute(query, params + (LIMIT + 1,))
            return cursor.fetchall()
    except mysql.connector.Error:
        raise DataUnavailable("Can't read expenses. Check MySQL and initialize the tracker.") from None


def page(month, category, rows=(), error=""):
    visible = rows[:LIMIT]
    total = sum(int(amount) for _, _, amount in visible)
    body = "".join(
        f"<tr><td>{escape(str(day))}</td><td>{escape(label)}</td>"
        f"<td class='amount'>{display_amount(int(amount))}</td></tr>"
        for day, label, amount in visible
    )
    if not body:
        body = "<tr><td colspan='3'>No expenses found.</td></tr>"
    by_category = {}
    for _, label, amount in visible:
        by_category[label] = by_category.get(label, 0) + int(amount)
    breakdown = "".join(
        f"<tr><td>{escape(label)}</td><td class='amount'>{display_amount(cents)}</td></tr>"
        for label, cents in sorted(by_category.items(), key=lambda item: (-item[1], item[0]))
    )
    category_table = (
        '<section aria-label="Shown category totals"><h2>Shown category totals</h2>'
        '<table><thead><tr><th scope="col">Category</th>'
        '<th scope="col" class="amount">Amount</th></tr></thead><tbody>'
        + breakdown + '</tbody></table></section>'
    ) if breakdown else ""
    notice = f"<p role='alert'>{escape(error)}</p>" if error else ""
    if len(rows) > LIMIT:
        notice += "<p>Showing the most recent 200 matches. Narrow the category to see fewer.</p>"
    results = "" if error else f"""
<section aria-label="Results">
<div class="summary"><div>Shown expenses<strong>{len(visible)}</strong></div>
<div>Shown total<strong>{display_amount(total)}</strong></div></div>
<table><thead><tr><th scope="col">Date</th><th scope="col">Category</th>
<th scope="col" class="amount">Amount</th></tr></thead><tbody>{body}</tbody></table>
</section>{category_table}"""
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Expense tracker</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#f4f6f8;color:#182230;font:16px/1.5 system-ui,sans-serif}}
main{{max-width:850px;margin:auto;padding:24px}}h1{{margin:0}}p{{color:#435165}}
form,.summary,table{{background:white;border:1px solid #d9e0e8;border-radius:10px;padding:16px}}
form,.summary{{display:flex;flex-wrap:wrap;gap:16px;align-items:end;margin:20px 0}}
label{{display:grid;gap:4px;flex:1;min-width:145px}}
input,button{{font:inherit;padding:9px;border:1px solid #8b99ae;border-radius:6px}}
button{{background:#244d9a;color:white;cursor:pointer}}:focus-visible{{outline:3px solid #2674c6;outline-offset:2px}}
.summary div{{flex:1;min-width:130px}}strong{{display:block;font-size:1.7rem}}
table{{width:100%;border-collapse:collapse;table-layout:fixed}}
th,td{{text-align:left;padding:10px;border-bottom:1px solid #d9e0e8;overflow-wrap:anywhere}}
.amount{{text-align:right;font-variant-numeric:tabular-nums}}
@media(max-width:480px){{main{{padding:12px}}th,td{{padding:7px;font-size:.9rem}}}}
</style></head><body><main><header><h1>Expenses</h1><p>Browse your local expenses by month and category.</p></header>
<form action="/" method="get">
<label>Month<input name="month" type="month" min="1000-01" max="9999-12" required value="{escape(month, quote=True)}"></label>
<label>Category<input name="category" maxlength="40" placeholder="All categories" value="{escape(category, quote=True)}"></label>
<button type="submit">Filter</button></form>
{notice}{results}<p>Add expenses using the existing tracker CLI.</p></main></body></html>"""


def create_app(loader=read_expenses, port=8765):
    def app(environ, start_response):
        status = "200 OK"
        month = date.today().isoformat()[:7]
        category = ""
        error = ""
        rows = ()
        if environ.get("HTTP_HOST") not in (f"127.0.0.1:{port}", f"localhost:{port}"):
            status, error = "403 Forbidden", "Use the local browser address."
        elif environ.get("REQUEST_METHOD") != "GET":
            status, error = "405 Method Not Allowed", "Only GET requests are supported."
        elif environ.get("PATH_INFO") != "/":
            status, error = "404 Not Found", "Page not found."
        else:
            try:
                query = environ.get("QUERY_STRING", "")
                if len(query) > 1024:
                    raise ValueError
                fields = parse_qs(query, keep_blank_values=True, max_num_fields=4, errors="strict")
                if set(fields) - {"month", "category"} or any(len(v) != 1 for v in fields.values()):
                    raise ValueError
                month = iso_month(fields.get("month", [month])[0])
                raw_category = fields.get("category", [""])[0]
                category = category_name(raw_category) if raw_category.strip() else ""
            except (argparse.ArgumentTypeError, ValueError, UnicodeError):
                status, error = "400 Bad Request", "Enter a valid month and category."
            else:
                try:
                    rows = loader(month, category)
                except DataUnavailable as exc:
                    status, error = "503 Service Unavailable", str(exc)
        content = page(month, category, rows, error).encode("utf-8")
        headers = [
            ("Content-Type", "text/html; charset=utf-8"),
            ("Content-Length", str(len(content))),
            ("Cache-Control", "no-store"),
            ("X-Content-Type-Options", "nosniff"),
            ("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"),
            ("Referrer-Policy", "no-referrer"),
        ]
        if status.startswith("405"):
            headers.append(("Allow", "GET"))
        start_response(status, headers)
        return [content]
    return app


if __name__ == "__main__":
    print("Open http://127.0.0.1:8765/ (Ctrl+C to stop).")
    with make_server("127.0.0.1", 8765, create_app()) as server:
        server.serve_forever()
