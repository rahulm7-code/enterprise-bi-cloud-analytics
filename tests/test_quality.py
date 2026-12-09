"""Offline rule registry and evaluation tests (SQL execution tested locally)."""
import unittest
from unittest.mock import Mock, patch
from src.quality import RULES, evaluate_quality, verify_full_snapshot, QualityResult, Finding
from src.source_contract import TableSpec


class QualityTests(unittest.TestCase):
    def setUp(self):
        self.conn = Mock()
        self.cursor = self.conn.cursor.return_value
        self.cursor.execute.return_value.fetchone.return_value = ('OlistEnterpriseDW',)

    def test_rule_registry(self):
        self.assertEqual(len(RULES), len({r.rule_id for r in RULES}))
        self.assertEqual(sum(r.severity == 'ERROR' for r in RULES), 26)
        self.assertEqual(sum(r.severity == 'WARNING' for r in RULES), 17)
        self.assertTrue(all(r.sql.startswith('SELECT ') for r in RULES))
        self.assertTrue(all(r.disposition == 'BLOCKED' for r in RULES if r.severity == 'ERROR'))

    def test_evaluation_collects_keys_and_classifies(self):
        selected = (RULES[0], next(r for r in RULES if r.rule_id == 'DQ-PAY-01'))
        self.cursor.fetchmany.side_effect = [[('a',), ('b',)], [], [('c|1',)], []]
        with patch('src.quality.RULES', selected):
            result = evaluate_quality(self.conn, 2)
        self.assertEqual((result.blocking, result.warnings), (2,1))
        self.assertEqual(result.counts, {selected[0].rule_id:2, selected[1].rule_id:1})
        self.assertEqual(result.findings[-1].business_key, 'c|1')
        self.conn.commit.assert_not_called()
        self.assertEqual(self.cursor.close.call_count, 2)

    def test_empty_findings(self):
        self.cursor.fetchmany.return_value = []
        result = evaluate_quality(self.conn)
        self.assertEqual((result.blocking,result.warnings), (0,0))
        self.assertEqual(len(result.counts), len(RULES))

    def test_wrong_database(self):
        self.cursor.execute.return_value.fetchone.return_value = ('master',)
        with self.assertRaisesRegex(RuntimeError, 'Incorrect target'):
            evaluate_quality(self.conn)
        self.cursor.execute.assert_called_once_with('SELECT DB_NAME();')
        self.cursor.close.assert_called_once()

    def test_failure_closes_cursor(self):
        self.cursor.fetchmany.side_effect = RuntimeError('read failed')
        with self.assertRaisesRegex(RuntimeError, 'read failed'):
            evaluate_quality(self.conn)
        self.assertEqual(self.cursor.close.call_count, 2)

    def test_invalid_batch_size(self):
        for size in (0,-1,True,1.5):
            with self.assertRaises(ValueError):
                evaluate_quality(self.conn, size)
        self.conn.cursor.assert_not_called()

    def test_full_snapshot_gate(self):
        self.cursor.execute.return_value.fetchone.side_effect = [('OlistEnterpriseDW',),(1,)]
        with patch('src.quality.TABLES', {'orders': TableSpec(('order_id',),2)}):
            with self.assertRaisesRegex(RuntimeError, 'baseline mismatch'):
                verify_full_snapshot(self.conn)
        self.assertEqual(self.cursor.close.call_count,2)

    def test_full_snapshot_accepts_expected_count(self):
        self.cursor.execute.return_value.fetchone.side_effect = [('OlistEnterpriseDW',),(2,)]
        with patch('src.quality.TABLES', {'orders': TableSpec(('order_id',),2)}):
            verify_full_snapshot(self.conn)
        self.conn.commit.assert_not_called()

    def test_findings_count_rule_hits_not_unique_keys(self):
        f=Finding('r','orders','a','WARNING','detail','RETAINED')
        result=QualityResult({'r':2},(f,f))
        self.assertEqual(result.warnings,2)


if __name__ == '__main__':
    unittest.main()
