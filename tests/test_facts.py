"""Offline SQL-contract and transaction-control tests for fact loading."""
import unittest
from unittest.mock import Mock, patch
from src.facts import FACTS, METRICS, FactResult, statements, load_facts, reconcile_facts


class FactTests(unittest.TestCase):
    def setUp(self):
        self.conn = Mock(autocommit=False)
        self.results = (FactResult('fact_order', 99441, 0, 99441),)
        self.metrics = (('delivered_orders', 96478),)
        for name, value in [('verify_full_snapshot', None), ('evaluate_quality', Mock(blocking=0, warnings=1128)), ('apply_facts', self.results), ('reconcile_facts', self.metrics)]:
            p = patch('src.facts.' + name, return_value=value)
            setattr(self, name, p.start())
            self.addCleanup(p.stop)

    def test_contract(self):
        self.assertEqual([len(f.columns) for f in FACTS], [18,11,8])
        self.assertEqual(sum(f.expected for f in FACTS), 315977)

    def test_no_business_key_updates(self):
        for f in FACTS:
            update, insert = statements(f)
            assignments = update.split(' SET ')[1].split(' FROM ')[0]
            for k in f.keys:
                self.assertNotIn(f'[{k}]=', assignments)
            self.assertIn('EXCEPT', update)
            self.assertIn('NOT EXISTS', insert)

    def test_unknown_spec(self):
        with self.assertRaises(ValueError): statements(None)

    def test_latest_review_tie_breaker(self):
        self.assertIn('ORDER BY review_answer_timestamp DESC, review_creation_date DESC, review_row_id DESC', FACTS[0].projection)
        self.assertIn('r.rn=1', FACTS[0].projection)

    def test_shipping_aggregate(self):
        self.assertIn('MAX(CASE WHEN', FACTS[0].projection)
        for f in FACTS[:2]:
            self.assertIn('o.order_delivered_carrier_date>i.shipping_limit_date', f.projection)
            self.assertIn('o.order_delivered_customer_date IS NOT NULL', f.projection)

    def test_payment_unknown_only_for_blank(self):
        self.assertIn("NULLIF(LTRIM(RTRIM(p.payment_type)), '') IS NULL THEN 0 ELSE m.payment_method_key", FACTS[2].projection)
        self.assertNotIn('COALESCE(m.payment_method_key', FACTS[2].projection)

    def test_success(self):
        results, metrics, warnings, _ = load_facts(self.conn)
        self.assertEqual((results, metrics, warnings), (self.results, self.metrics, 1128))
        self.conn.commit.assert_called_once()
        self.conn.rollback.assert_not_called()

    def test_autocommit_rejected(self):
        self.conn.autocommit = True
        with self.assertRaises(RuntimeError): load_facts(self.conn)
        self.verify_full_snapshot.assert_not_called()

    def test_blocking_findings(self):
        self.evaluate_quality.return_value.blocking = 1
        with self.assertRaisesRegex(RuntimeError, 'Blocking'): load_facts(self.conn)
        self.apply_facts.assert_not_called()
        self.conn.commit.assert_not_called()
        self.conn.rollback.assert_called_once()

    def test_transform_failure(self):
        self.apply_facts.side_effect = RuntimeError('projection mismatch')
        with self.assertRaisesRegex(RuntimeError, 'projection'): load_facts(self.conn)
        self.conn.commit.assert_not_called()
        self.conn.rollback.assert_called_once()

    def test_reconciliation_failure(self):
        self.reconcile_facts.side_effect = RuntimeError('metric mismatch')
        with self.assertRaisesRegex(RuntimeError, 'metric'): load_facts(self.conn)
        self.conn.commit.assert_not_called()
        self.conn.rollback.assert_called_once()

    def test_commit_failure(self):
        self.conn.commit.side_effect = RuntimeError('commit failure')
        with self.assertRaises(RuntimeError): load_facts(self.conn)
        self.conn.rollback.assert_called_once()

    def test_independent_metric_mismatch(self):
        with patch('src.facts.require_target'), patch('src.facts.scalar', side_effect=[METRICS[0][3], 0]):
            with self.assertRaisesRegex(RuntimeError, 'item_price'): reconcile_facts(self.conn)
        self.conn.cursor.return_value.close.assert_called_once()


if __name__ == '__main__':
    unittest.main()
