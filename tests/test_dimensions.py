"""Offline tests for dimension SQL generation and transaction control."""
import unittest
from unittest.mock import Mock, patch
from src.dimensions import DIMENSIONS, DimensionResult, statements, load_dimensions, apply_dimensions, affected

class DimensionTests(unittest.TestCase):
    def setUp(self):
        self.conn = Mock(autocommit=False)
        self.result = (DimensionResult('dim_date', 0, 0, 1827),)
        self.patches = [patch('src.dimensions.verify_full_snapshot'), patch('src.dimensions.evaluate_quality', return_value=Mock(blocking=0,warnings=1128)), patch('src.dimensions.apply_dimensions', return_value=self.result)]
        self.mocks = [p.start() for p in self.patches]
        for p in self.patches: self.addCleanup(p.stop)

    def test_registry(self):
        self.assertEqual(len(DIMENSIONS),5)
        self.assertEqual(sum(d.expected for d in DIMENSIONS)+1828,137328)

    def test_no_surrogate_update(self):
        for spec in DIMENSIONS:
            update, insert = statements(spec)
            self.assertNotIn(f'[{spec.key}]', insert)
            if update: self.assertNotIn(f'[{spec.key}]', update)
            self.assertIn('NOT EXISTS', insert)

    def test_nullable_attribute_comparison(self):
        self.assertIn('EXCEPT', statements(DIMENSIONS[0])[0])
        self.assertIn('CONVERT(varbinary(8000)', statements(DIMENSIONS[0])[0])

    def test_status_insert_only(self):
        self.assertIsNone(statements(DIMENSIONS[3])[0])

    def test_unregistered_spec(self):
        with self.assertRaises(ValueError): statements(None)

    def test_rowcount(self):
        cursor=Mock(); cursor.execute.return_value.fetchone.return_value=(3,)
        self.assertEqual(affected(cursor,'UPDATE example SET x=1;'),3)
        self.assertIn('@@ROWCOUNT',cursor.execute.call_args.args[0])

    def test_success(self):
        results,warnings,_ = load_dimensions(self.conn)
        self.assertEqual(results,self.result); self.assertEqual(warnings,1128)
        self.conn.commit.assert_called_once(); self.conn.rollback.assert_not_called()

    def test_blocking(self):
        self.mocks[1].return_value.blocking=1
        with self.assertRaisesRegex(RuntimeError,'Blocking'): load_dimensions(self.conn)
        self.mocks[2].assert_not_called(); self.conn.rollback.assert_called_once(); self.conn.commit.assert_not_called()

    def test_load_failure(self):
        self.mocks[2].side_effect=RuntimeError('mismatch')
        with self.assertRaisesRegex(RuntimeError,'mismatch'): load_dimensions(self.conn)
        self.conn.rollback.assert_called_once(); self.conn.commit.assert_not_called()

    def test_autocommit(self):
        self.conn.autocommit=True
        with self.assertRaises(RuntimeError): load_dimensions(self.conn)
        self.mocks[0].assert_not_called()

    def test_commit_failure(self):
        self.conn.commit.side_effect=RuntimeError('commit failed')
        with self.assertRaises(RuntimeError): load_dimensions(self.conn)
        self.conn.rollback.assert_called_once()
