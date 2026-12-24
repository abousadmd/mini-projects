import argparse
import csv
import io
import sys
import tempfile
import types
import unittest
from contextlib import redirect_stdout, redirect_stderr
from datetime import date
from pathlib import Path
from unittest.mock import MagicMock, patch

from tracker import export_csv, main


class ExportTests(unittest.TestCase):
    def test_exact_amounts_and_csv_escaping(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "expenses.csv"
            export_csv([
                (date(2026, 12, 1), 'café, "snacks"', 30),
                (date(9999, 12, 31), "=1+1", 99_999_999_999),
                (date(2026, 12, 2), "@example", 1),
            ], path)
            self.assertTrue(path.read_bytes().startswith(b"\xef\xbb\xbf"))
            with path.open(encoding="utf-8-sig", newline="") as stream:
                self.assertEqual(list(csv.reader(stream)), [
                    ["date", "category", "amount"],
                    ["2026-12-01", 'café, "snacks"', "0.30"],
                    ["9999-12-31", "'=1+1", "999999999.99"],
                    ["2026-12-02", "'@example", "0.01"],
                ])

    def test_empty_export_keeps_header(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "empty.csv"
            export_csv([], path)
            self.assertEqual(path.read_text(encoding="utf-8-sig"), "date,category,amount\n")

    def test_refuses_to_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "existing.csv"
            path.write_text("original")
            with self.assertRaises(FileExistsError):
                export_csv([], path)
            self.assertEqual(path.read_text(), "original")

    def test_cli_uses_existing_filtered_read_without_insert(self):
        mysql = types.ModuleType("mysql")
        connector = types.ModuleType("mysql.connector")
        connector.Error = type("FakeError", (Exception,), {})
        connector.connect = MagicMock()
        mysql.connector = connector
        db = connector.connect.return_value
        cursor = db.cursor.return_value
        cursor.fetchall.return_value = [(date(2026, 12, 31), "food", 20)]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "december.csv"
            with patch.dict(sys.modules, {"mysql": mysql, "mysql.connector": connector}), patch.dict(
                "os.environ", {"EXPENSE_DB_USER": "fixture", "EXPENSE_DB_NAME": "fixture", "EXPENSE_DB_SOCKET": ""}, clear=True
            ), redirect_stdout(io.StringIO()) as output:
                result = main(["export", "--month", "2026-12", "--output", str(path)])
            self.assertEqual(result, 0)
            self.assertIn("Exported 1 expenses", output.getvalue())
            self.assertEqual(cursor.execute.call_count, 2)
            sql, params = cursor.execute.call_args.args
            self.assertEqual(sql, "SELECT spent_on, category, amount FROM expenses WHERE spent_on BETWEEN %s AND %s ORDER BY spent_on DESC, id DESC")
            self.assertEqual(params, (date(2026, 12, 1), date(2026, 12, 31)))
            db.commit.assert_not_called()
            db.close.assert_called_once()
            self.assertIn("2026-12-31,food,0.20", path.read_text(encoding="utf-8-sig"))

    def test_invalid_month_creates_no_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bad.csv"
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
                main(["export", "--month", "2026-13", "--output", str(path)])
            self.assertEqual(error.exception.code, 2)
            self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
