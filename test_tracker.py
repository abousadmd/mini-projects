import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tracker import cents, display_amount


class MoneyTests(unittest.TestCase):
    def test_amounts_are_exact(self):
        self.assertEqual(cents("0.10") + cents("0.20"), 30)
        self.assertEqual(display_amount(30), "0.30")


class EntryPointTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.db = Path(temporary.name) / "ledger.sqlite3"

    def cli(self, *args):
        script = Path(__file__).with_name("tracker.py")
        return subprocess.run(
            [sys.executable, str(script), "--db", str(self.db), *args],
            text=True, capture_output=True, timeout=5,
        )

    def test_persistence_and_monthly_summary(self):
        for amount, category, day in (
            ("12.50", " Food ", "2026-01-12"),
            ("2.25", "FOOD", "2026-01-13"),
            ("4", "Bus", "2026-02-01"),
        ):
            self.assertEqual(self.cli("add", amount, category, "--date", day).returncode, 0)
        result = self.cli("summary", "--month", "2026-01")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.splitlines(), ["food: 14.75", "Total: 14.75"])
        self.assertIn("bus: 4.00", self.cli("summary").stdout)

    def test_list_does_not_show_other_months(self):
        self.assertEqual(self.cli("add", "3.99", "book", "--date", "2026-02-03").returncode, 0)
        self.assertEqual(self.cli("list", "--month", "2026-02").stdout.strip(), "2026-02-03 | book | 3.99")
        self.assertEqual(self.cli("list", "--month", "2026-01").stdout.strip(), "No expenses found.")

    def test_rejects_invalid_amount_and_calendar_dates(self):
        for amount in ("0", "-1", "1.001", "NaN", "1e2"):
            self.assertEqual(self.cli("add", amount, "food").returncode, 2)
        self.assertEqual(self.cli("add", "1", "food", "--date", "2026-02-29").returncode, 2)
        self.assertEqual(self.cli("summary", "--month", "2026-13").returncode, 2)
        self.assertFalse(self.db.exists())


if __name__ == "__main__":
    unittest.main()
