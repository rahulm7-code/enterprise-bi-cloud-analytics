"""Offline tests for extraction contracts, batching and resource cleanup."""
from datetime import datetime
from decimal import Decimal
import unittest
from unittest.mock import Mock

from src.extract import count_rows, extract_batches, select_sql
from src.source_contract import TABLES


class ExtractionTests(unittest.TestCase):
    def setUp(self):
        self.source = Mock()
        self.cursor = self.source.cursor.return_value
        self.cursor.description = [(c,) for c in TABLES['order_payments'].columns]

    def test_source_contract(self):
        self.assertEqual(len(TABLES), 9)
        self.assertEqual(sum(len(s.columns) for s in TABLES.values()), 54)
        self.assertEqual(sum(s.baseline_rows for s in TABLES.values()), 569774)
        self.assertEqual(TABLES['order_reviews'].columns[0], 'review_row_id')

    def test_explicit_select(self):
        self.assertEqual(select_sql('order_payments'),
                         'SELECT [order_id], [payment_sequential], [payment_type], '
                         '[payment_installments], [payment_value] FROM [core].[order_payments];')

    def test_unknown_table_rejected_before_cursor(self):
        with self.assertRaises(ValueError):
            with extract_batches(self.source, 'orders; DROP TABLE orders', 2):
                pass
        self.source.cursor.assert_not_called()

    def test_invalid_batch_sizes(self):
        for size in (0, -1, True, 1.5, 100001):
            with self.subTest(size=size), self.assertRaises(ValueError):
                with extract_batches(self.source, 'order_payments', size):
                    pass
        self.source.cursor.assert_not_called()

    def test_batches_preserve_decimal_and_null(self):
        a = ('a', 1, 'credit_card', 2, Decimal('19.99'))
        b = ('b', 1, None, None, None)
        c = ('c', 1, 'voucher', 1, Decimal('0.00'))
        self.cursor.fetchmany.side_effect = [[a, b], [c], []]
        with extract_batches(self.source, 'order_payments', 2) as stream:
            self.assertEqual(list(stream), [[a, b], [c]])
        self.assertEqual(self.cursor.fetchmany.call_count, 3)
        self.cursor.fetchmany.assert_called_with(2)
        self.cursor.close.assert_called_once()

    def test_reviews_preserve_native_values(self):
        self.cursor.description = [(c,) for c in TABLES['order_reviews'].columns]
        now = datetime(2017, 1, 1)
        row = (7, 'r', 'o', 5, None, 'Ótimo!', now, now)
        self.cursor.fetchmany.side_effect = [[row], []]
        with extract_batches(self.source, 'order_reviews', 2) as stream:
            self.assertEqual(list(stream), [[row]])

    def test_empty_result(self):
        self.cursor.fetchmany.return_value = []
        with extract_batches(self.source, 'order_payments', 2) as stream:
            self.assertEqual(list(stream), [])
        self.cursor.close.assert_called_once()

    def test_column_mismatch_closes_cursor(self):
        self.cursor.description = [('wrong_column',)]
        with self.assertRaises(RuntimeError):
            with extract_batches(self.source, 'order_payments', 2):
                pass
        self.cursor.close.assert_called_once()

    def test_consumer_failure_closes_cursor(self):
        with self.assertRaises(RuntimeError):
            with extract_batches(self.source, 'order_payments', 2):
                raise RuntimeError('consumer failure')
        self.cursor.close.assert_called_once()

    def test_count_rows(self):
        self.cursor.execute.return_value.fetchone.return_value = (3,)
        self.assertEqual(count_rows(self.source, 'order_payments'), 3)
        self.cursor.execute.assert_called_once_with('SELECT COUNT_BIG(*) FROM [core].[order_payments];')
        self.cursor.close.assert_called_once()

    def test_fetch_failure_closes_cursor(self):
        self.cursor.fetchmany.side_effect = RuntimeError('network failure')
        with self.assertRaises(RuntimeError):
            with extract_batches(self.source, 'order_payments', 2) as stream:
                list(stream)
        self.cursor.close.assert_called_once()


if __name__ == '__main__':
    unittest.main()
