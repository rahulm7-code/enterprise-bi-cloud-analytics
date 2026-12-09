"""Offline configuration and connection guard tests; no SQL Server required."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from src.config import ROOT, load_settings
from src.db import build_connection_string, database_connection


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.example = ROOT / "config" / "settings.example.json"
        self.settings = load_settings(self.example)

    def invalid(self, **changes):
        data = json.loads(self.example.read_text(encoding="utf-8"))
        data.update(changes)
        with TemporaryDirectory() as temp:
            path = Path(temp) / "settings.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_settings(path)

    def test_example_configuration(self):
        self.assertEqual(self.settings.server, r".\SQLEXPRESS")
        self.assertEqual(self.settings.batch_size, 2000)

    def test_reject_swapped_database_names(self):
        self.invalid(source_database="OlistEnterpriseDW", target_database="OlistBusinessAnalysis")

    def test_reject_connection_string_injection(self):
        self.invalid(server=".;DATABASE=master")

    def test_reject_invalid_batch_size(self):
        self.invalid(batch_size=0)

    def test_reject_unknown_setting(self):
        self.invalid(password="not-permitted")

    def test_connection_string_roles(self):
        source = build_connection_string(self.settings, "source")
        target = build_connection_string(self.settings, "target")
        self.assertIn("DATABASE={OlistBusinessAnalysis};", source)
        self.assertIn("DATABASE={OlistEnterpriseDW};", target)
        self.assertIn("Trusted_Connection=yes;", source)
        self.assertIn("Encrypt=yes;", target)
        with self.assertRaises(ValueError):
            build_connection_string(self.settings, "invalid")


class ConnectionTests(unittest.TestCase):
    def setUp(self):
        self.settings = load_settings(ROOT / "config" / "settings.example.json")

    def fake_connection(self, database):
        conn = Mock()
        conn.autocommit = True
        cursor = conn.cursor.return_value
        cursor.execute.return_value.fetchone.return_value = (database,)
        return conn, Mock(return_value=conn)

    def test_source_autocommit_and_cleanup(self):
        conn, factory = self.fake_connection("OlistBusinessAnalysis")
        with database_connection(self.settings, "source", connect=factory) as actual:
            self.assertIs(actual, conn)
            self.assertTrue(actual.autocommit)
        conn.close.assert_called_once()
        conn.commit.assert_not_called()

    def test_target_explicit_transactions(self):
        conn, factory = self.fake_connection("OlistEnterpriseDW")
        with database_connection(self.settings, "target", connect=factory) as actual:
            self.assertFalse(actual.autocommit)
        conn.close.assert_called_once()
        conn.commit.assert_not_called()

    def test_context_mismatch_closes_connection(self):
        conn, factory = self.fake_connection("master")
        with self.assertRaises(RuntimeError):
            with database_connection(self.settings, "target", connect=factory):
                self.fail("Incorrect database context must not be yielded.")
        conn.close.assert_called_once()

    def test_cleanup_after_caller_exception(self):
        conn, factory = self.fake_connection("OlistEnterpriseDW")
        with self.assertRaises(RuntimeError):
            with database_connection(self.settings, "target", connect=factory):
                raise RuntimeError("simulated failure")
        conn.close.assert_called_once()
        conn.commit.assert_not_called()


if __name__ == "__main__":
    unittest.main()
