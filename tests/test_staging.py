"""Offline tests for full staging load control flow, using mock connections."""
from contextlib import contextmanager
from decimal import Decimal
import unittest
from unittest.mock import Mock, patch

from src.source_contract import TableSpec
from src.staging import insert_sql, refresh_staging


class StagingTests(unittest.TestCase):
    def setUp(self):
        self.source, self.target = Mock(), Mock()
        self.source.autocommit, self.target.autocommit = True, False
        self.source.cursor.return_value.execute.return_value.fetchone.return_value = ('OlistBusinessAnalysis',)
        self.target.cursor.return_value.execute.return_value.fetchone.side_effect = [('OlistEnterpriseDW',), (2,)]
        self.data = [('a', Decimal('12.34')), ('b', None)]
        self.totals = {'item_price': Decimal('12.34'), 'item_freight': Decimal('0'), 'payment_value': None}
        self.patches = [
            patch('src.staging.TABLES', {'orders': TableSpec(('id', 'amount'), 2)}),
            patch('src.staging.count_rows', return_value=2),
            patch('src.staging._financial_totals', return_value=self.totals),
            patch('src.staging.extract_batches', side_effect=self.stream),
        ]
        self.mocks = [p.start() for p in self.patches]
        for p in self.patches:
            self.addCleanup(p.stop)

    @contextmanager
    def stream(self, source, name, size):
        yield iter([self.data])

    def run_load(self):
        return refresh_staging(self.source, self.target, 2)

    def test_parameterized_sql(self):
        self.assertEqual(insert_sql('orders'), 'INSERT INTO [stg].[orders] ([id], [amount]) VALUES (?, ?);')

    def test_unknown_table(self):
        with self.assertRaises(ValueError):
            insert_sql('orders; DELETE FROM dw.fact_order')

    def test_success_commits_and_preserves_values(self):
        result = self.run_load()
        self.target.commit.assert_called_once()
        self.target.rollback.assert_not_called()
        self.target.cursor.return_value.executemany.assert_called_once_with(insert_sql('orders'), self.data)
        self.target.cursor.return_value.execute.assert_any_call('DELETE FROM [stg].[orders];')
        self.assertEqual(result.tables[0].staged_rows, 2)
        self.assertEqual(result.financial_totals, self.totals)

    def test_insert_failure_rolls_back(self):
        self.target.cursor.return_value.executemany.side_effect = RuntimeError('insert failed')
        with self.assertRaisesRegex(RuntimeError, 'insert failed'):
            self.run_load()
        self.target.rollback.assert_called_once()
        self.target.commit.assert_not_called()

    def test_count_mismatch_rolls_back(self):
        self.target.cursor.return_value.execute.return_value.fetchone.side_effect = [('OlistEnterpriseDW',), (1,)]
        with self.assertRaisesRegex(RuntimeError, 'Count mismatch'):
            self.run_load()
        self.target.rollback.assert_called_once()
        self.target.commit.assert_not_called()

    def test_financial_mismatch_rolls_back(self):
        self.mocks[2].side_effect = [self.totals, {**self.totals, 'item_price': Decimal('0')}]
        with self.assertRaisesRegex(RuntimeError, 'financial totals differ'):
            self.run_load()
        self.target.rollback.assert_called_once()
        self.target.commit.assert_not_called()

    def test_changed_baseline_prevents_writes(self):
        self.mocks[1].return_value = 3
        with self.assertRaisesRegex(RuntimeError, 'Source baseline mismatch'):
            self.run_load()
        self.target.cursor.return_value.executemany.assert_not_called()
        self.target.commit.assert_not_called()
        self.target.rollback.assert_called_once()

    def test_changed_source_during_load_rolls_back(self):
        self.mocks[1].side_effect = [2, 3]
        with self.assertRaisesRegex(RuntimeError, 'Source counts changed'):
            self.run_load()
        self.target.rollback.assert_called_once()
        self.target.commit.assert_not_called()

    def test_incorrect_target_context_prevents_writes(self):
        self.target.cursor.return_value.execute.return_value.fetchone.side_effect = [('master',)]
        with self.assertRaisesRegex(RuntimeError, 'Incorrect target'):
            self.run_load()
        self.target.cursor.return_value.executemany.assert_not_called()
        self.target.commit.assert_not_called()

    def test_autocommit_target_rejected(self):
        self.target.autocommit = True
        with self.assertRaises(ValueError):
            self.run_load()
        self.target.cursor.assert_not_called()

    def test_caller_owned_success_does_not_commit(self):
        result = refresh_staging(self.source, self.target, 2, commit=False)
        self.assertEqual(result.tables[0].staged_rows, 2)
        self.target.commit.assert_not_called()
        self.target.rollback.assert_not_called()

    def test_caller_owned_failure_does_not_rollback(self):
        self.target.cursor.return_value.executemany.side_effect = RuntimeError('insert failed')
        with self.assertRaisesRegex(RuntimeError, 'insert failed'):
            refresh_staging(self.source, self.target, 2, commit=False)
        self.target.commit.assert_not_called()
        self.target.rollback.assert_not_called()

    def test_commit_failure_attempts_rollback(self):
        self.target.commit.side_effect = RuntimeError('commit failed')
        with self.assertRaisesRegex(RuntimeError, 'commit failed'):
            self.run_load()
        self.target.rollback.assert_called_once()


if __name__ == '__main__':
    unittest.main()
