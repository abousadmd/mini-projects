import os
import sys
import types
import unittest
from datetime import date
from unittest.mock import Mock, patch
from wsgiref.util import setup_testing_defaults
from wsgiref.validate import validator

from web import DataUnavailable, create_app, read_expenses


class WebTests(unittest.TestCase):
    def request(self, loader, query="", method="GET", path="/", host="127.0.0.1:8765"):
        env = {}
        setup_testing_defaults(env)
        env.update(QUERY_STRING=query, REQUEST_METHOD=method, PATH_INFO=path, HTTP_HOST=host)
        result = {}

        def start(status, headers, exc_info=None):
            result.update(status=status, headers=dict(headers))
            return lambda data: None

        response = validator(create_app(loader))(env, start)
        try:
            result["body"] = b"".join(response).decode("utf-8")
        finally:
            response.close()
        return result

    def test_filtered_view_escapes_labels_and_totals_exact_cents(self):
        loader = Mock(return_value=[
            (date(2026, 12, 1), "<script>alert(1)</script>", 10),
            (date(2026, 12, 2), "food", 20),
        ])
        result = self.request(loader, "month=2026-12&category=+Food+")
        loader.assert_called_once_with("2026-12", "food")
        self.assertEqual(result["status"], "200 OK")
        self.assertIn("0.30", result["body"])
        self.assertNotIn("<script>", result["body"])
        self.assertIn("&lt;script&gt;", result["body"])
        self.assertEqual(result["headers"]["Cache-Control"], "no-store")

    def test_invalid_requests_never_read_database(self):
        for query, method, path, host, status in [
            ("month=2026-13", "GET", "/", "127.0.0.1:8765", "400"),
            ("month=2026-12&month=2026-11", "GET", "/", "127.0.0.1:8765", "400"),
            ("category=" + "x"*41, "GET", "/", "127.0.0.1:8765", "400"),
            ("", "POST", "/", "127.0.0.1:8765", "405"),
            ("", "GET", "/unknown", "127.0.0.1:8765", "404"),
            ("", "GET", "/", "untrusted.example", "403"),
        ]:
            loader = Mock()
            self.assertTrue(self.request(loader, query, method, path, host)["status"].startswith(status))
            loader.assert_not_called()

    def test_empty_and_unavailable(self):
        self.assertIn("No expenses found", self.request(Mock(return_value=[]))["body"])
        result = self.request(Mock(side_effect=DataUnavailable("Database unavailable.")))
        self.assertEqual(result["status"], "503 Service Unavailable")
        self.assertIn("Database unavailable.", result["body"])

    def test_result_limit_labels_partial_total(self):
        result = self.request(Mock(return_value=[(date(2026, 12, 1), "food", 1)]*201))
        self.assertIn("Showing the most recent 200 matches", result["body"])
        self.assertIn("2.00", result["body"])
        self.assertNotIn("2.01", result["body"])

    def test_category_breakdown_sorts_and_keeps_exact_cents(self):
        day = date(2026, 12, 1)
        result = self.request(Mock(return_value=[(day, "food", 10), (day, "food", 20), (day, "<other>", 15)]))
        section = result["body"].split('aria-label="Shown category totals"')[1]
        self.assertIn("0.30", section)
        self.assertIn("0.15", section)
        self.assertLess(section.index("food"), section.index("&lt;other&gt;"))
        self.assertNotIn("<other>", section)

    def test_category_breakdown_matches_only_visible_rows(self):
        day = date(2026, 12, 1)
        rows = [(day, "food", 1)] * 200 + [(day, "excluded", 999)]
        result = self.request(Mock(return_value=rows))
        section = result["body"].split('aria-label="Shown category totals"')[1]
        self.assertIn("2.00", section)
        self.assertNotIn("excluded", section)
        self.assertNotIn('aria-label="Shown category totals"', self.request(Mock(return_value=[]))["body"])

    def test_mysql_read_is_parameterized_and_never_writes(self):
        mysql = types.ModuleType("mysql")
        connector = types.ModuleType("mysql.connector")
        connector.Error = type("FakeError", (Exception,), {})
        connector.connect = Mock()
        mysql.connector = connector
        db = connector.connect.return_value
        cursor = db.cursor.return_value
        cursor.fetchall.return_value = []
        with patch.dict(sys.modules, {"mysql": mysql, "mysql.connector": connector}), patch.dict(
            os.environ, {"EXPENSE_DB_USER": "fixture", "EXPENSE_DB_NAME": "fixture"}, clear=True
        ):
            read_expenses("2026-12", "' or 1=1")
        cursor.execute.assert_called_once_with(
            "SELECT spent_on, category, amount FROM expenses WHERE spent_on BETWEEN %s AND %s"
            " AND category = %s ORDER BY spent_on DESC, id DESC LIMIT %s",
            (date(2026, 12, 1), date(2026, 12, 31), "' or 1=1", 201),
        )
        db.commit.assert_not_called()
        db.close.assert_called_once()
        cursor.close.assert_called_once()
