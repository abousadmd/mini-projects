# Python expense tracker

A local command-line app for recording and grouping expenses. It uses Python 3.9+ and its built-in SQLite support. No packages or account required.

```sh
python tracker.py add 12.50 groceries --date 2026-01-12
python tracker.py add 4.25 transport --date 2026-01-13
python tracker.py list --month 2026-01
python tracker.py summary --month 2026-01
```

The example summary totals **16.75**. The date defaults to today. Omit `--month` to see all records. Use `--db path/to/demo.sqlite3` **before** the command to work in a separate ledger.

Amounts are stored as integer cents. This demo assumes a single currency and does not convert currencies. The generated database is local and unencrypted; do not commit databases containing real transactions.

Run the tests with `python -m unittest -v`. Integration tests launch the same CLI shown above and use disposable files.
