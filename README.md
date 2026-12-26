# Python expense tracker

Record expenses in the command line, export CSV reports, and browse them in a local web page. This version uses a local MySQL database. Amounts stay in integer cents.

## Set up

Use Python and an existing local MySQL 8.4 server. Create a database (for example, `expenses`) and a dedicated local user. Give that user only `CREATE`, `SELECT` and `INSERT` on this database. Use a database that does not contain unrelated tables.

```sh
python -m pip install -r requirements.txt
```

Set these environment variables in the shell you run the app from:

- `EXPENSE_DB_NAME`: the database name.
- `EXPENSE_DB_USER`: the dedicated local user.
- `EXPENSE_DB_PASSWORD`: the user's password. Keep it out of source files and screenshots.
- `EXPENSE_DB_PORT`: optional; defaults to `3306` on `127.0.0.1`.
- `EXPENSE_DB_SOCKET`: optional Unix socket path for a local server. If set, the app uses the socket instead of TCP.

## Try it

```sh
python tracker.py add 12.50 groceries --date 2026-01-12
python tracker.py add 4.25 transport --date 2026-01-13
python tracker.py list --month 2026-01
python tracker.py summary --month 2026-01
python tracker.py export --month 2026-01 --output january.csv
```

The example total is **16.75**. The date defaults to today. Omit `--month` to see all records. Dates from `1000-01-01` to `9999-12-31` are supported. The tracker assumes one currency and does not convert currencies.

The CSV has date, category and amount columns. Open it in Excel or import it into another spreadsheet. It uses UTF-8 with a BOM, keeps two decimal places and guards formula-like categories with a leading apostrophe. Exporting refuses to overwrite an existing file; an empty result still includes the header.

The old `--db` file option is no longer used. Existing SQLite files are not read, modified or imported. Keep a copy if you used the old version.

## Local web view

After adding an expense through the CLI (or running `python tracker.py list` to initialize the table), leave the same database settings in your shell and run:

```sh
python web.py
```

Open http://127.0.0.1:8765/ and filter by month or category. The view is read-only and shows the most recent 200 matching expenses, with a total of the displayed rows and a category breakdown sorted by spending. Both totals cover only the displayed rows. It does not change the database schema. Stop it with Ctrl+C. This is a local development server, not a public or multi-user service.

## Tests

Run `python -m unittest -v`. To include the MySQL test, set `EXPENSE_TEST_DB_NAME` to a new, disposable database named `expense_test_<suffix>`. Use a test user with permission to create, read and insert in that database. The test writes five synthetic expenses and leaves them there; drop that disposable database when finished. Without this setting, the MySQL test is skipped.

Verified with Python 3.13.17, MySQL Community Server 8.4.13, and Connector/Python 26.10.0. The MySQL migration passed all three original tests, including a server restart. The CSV tests use synthetic rows and a mocked connector to exercise the existing read query; they do not require MySQL.

The web tests exercise the WSGI routes, validation, escaping, totals and parameterized MySQL query using synthetic data and a mocked connector. They do not test a live MySQL connection.
