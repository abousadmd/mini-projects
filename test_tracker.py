import os
import re
import subprocess
import sys
import unittest
from datetime import date
from pathlib import Path

from tracker import cents, display_amount, month_bounds


class MoneyTests(unittest.TestCase):
    def test_amounts_are_exact(self):
        self.assertEqual(cents("0.10") + cents("0.20"), 30)
        self.assertEqual(display_amount(30), "0.30")
        self.assertEqual(cents("999999999.99"), 99_999_999_999)

    def test_supported_month_boundaries(self):
        self.assertEqual(month_bounds("1000-01")[0], date(1000, 1, 1))
        self.assertEqual(month_bounds("2000-02")[1], date(2000, 2, 29))
        self.assertEqual(month_bounds("9999-12")[1], date(9999, 12, 31))


@unittest.skipUnless(os.getenv("EXPENSE_TEST_DB_NAME"), "set EXPENSE_TEST_DB_NAME for real MySQL tests")
class MySQLTests(unittest.TestCase):
    def test_cli_in_fresh_mysql_schema(self):
        name = os.environ["EXPENSE_TEST_DB_NAME"]
        self.assertRegex(name, re.compile(r"^expense_test_[a-z0-9_]+$"))
        self.assertNotEqual(name, os.getenv("EXPENSE_DB_NAME"))
        env = {**os.environ, "EXPENSE_DB_NAME": name}

        def cli(*args, code=0):
            script = Path(__file__).with_name("tracker.py")
            result = subprocess.run(
                [sys.executable, str(script), *args],
                env=env, text=True, capture_output=True, timeout=10,
            )
            self.assertEqual(result.returncode, code, result.stderr)
            return result.stdout.splitlines()

        initial = cli("list")
        self.assertEqual(initial, ["No expenses found."], "use a fresh disposable schema")
        cli("add", "0.10", " Food ", "--date", "2026-12-01")
        cli("add", "0.20", "FOOD", "--date", "2026-12-31")
        cli("add", "4", "Bus", "--date", "2027-01-01")
        self.assertEqual(cli("summary", "--month", "2026-12"), ["food: 0.30", "Total: 0.30"])
        self.assertEqual(cli("list", "--month", "2027-01"), ["2027-01-01 | bus | 4.00"])
        cli("add", "999999999.99", "Book", "--date", "9999-12-31")
        self.assertEqual(cli("list", "--month", "9999-12"), ["9999-12-31 | book | 999999999.99"])
        self.assertEqual(cli("summary", "--month", "9999-12"), ["book: 999999999.99", "Total: 999999999.99"])
        cli("add", "1", "Book", "--date", "1000-01-01")
        self.assertEqual(cli("list", "--month", "1000-01"), ["1000-01-01 | book | 1.00"])

        before = cli("list")
        self.assertEqual(len(before), 5)
        for amount in ("0", "-1", "1.001", "NaN", "1e2", "1000000000.00"):
            cli("add", amount, "food", code=2)
        for invalid in ("2026-02-29", "0999-12-31", "10000-01-01"):
            cli("add", "1", "food", "--date", invalid, code=2)
        cli("summary", "--month", "2026-13", code=2)
        self.assertEqual(cli("list"), before)


if __name__ == "__main__":
    unittest.main()
