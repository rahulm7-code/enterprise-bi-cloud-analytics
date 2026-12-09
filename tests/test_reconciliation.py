import unittest
from unittest.mock import Mock, patch
from decimal import Decimal
from src.reconciliation import SOURCE,TARGET,queries,compare_kpis,require_match,read_metrics,KPI_COUNT,KPIReconciliationError
import re

class ReconciliationTests(unittest.TestCase):
    def test_queries_use_correct_layers(self):
        left=' '.join(queries(SOURCE));right=' '.join(queries(TARGET))
        self.assertIn('analytics.order_financials',left)
        self.assertIn('analytics.order_latest_review',left)
        self.assertNotIn('dw.',left)
        self.assertNotIn('stg.',right)
        self.assertNotIn('core.',right)
        self.assertNotIn('analytics.',right)
        self.assertIn('GROUP BY i.order_id',right)
        self.assertEqual(len(tuple(queries(SOURCE))),7)

    def test_metric_alias_contract(self):
        # Top-level metric aliases are identical across the two query sets.
        # Remove relation-specific CTE prefixes, and ignore casts' AS types.
        def names(rel):
            result=[]
            for q in queries(rel):
                # metric SELECT follows the final CTE closing paren
                main=re.split(r'\)\s+SELECT\s+',q,flags=re.I)[-1]
                result += re.findall(r'\bAS\s+([a-z_][a-z_0-9]*)\b(?!\s*\()',main,re.I)
            return [n for n in result if n.lower() not in ('decimal','int')]
        self.assertEqual(names(SOURCE),names(TARGET))
        self.assertEqual(len(names(SOURCE)),KPI_COUNT)
        self.assertEqual(len(set(names(SOURCE))),KPI_COUNT)

    @patch('src.reconciliation.read_metrics')
    def test_comparison_preserves_actual_values(self,read):
        read.side_effect=[{'value':Decimal('1.25')},{'value':Decimal('1.26')}]
        rows=compare_kpis(Mock(),Mock())
        self.assertEqual(rows,(('value',Decimal('1.25'),Decimal('1.26')),))
        with self.assertRaisesRegex(KPIReconciliationError,'value'):
            require_match(rows)

    @patch('src.reconciliation.read_metrics')
    def test_different_metric_names_block(self,read):
        read.side_effect=[{'a':Decimal(1)},{'b':Decimal(1)}]
        with self.assertRaises(KPIReconciliationError): compare_kpis(Mock(),Mock())

    def test_exact_match(self):
        require_match((('a',Decimal('1.00'),Decimal('1')),))

    def test_wrong_database_closes_cursor(self):
        conn=Mock();cur=conn.cursor.return_value
        cur.execute.return_value.fetchone.return_value=('wrong',)
        with self.assertRaises(ValueError):read_metrics(conn,'source')
        cur.close.assert_called_once()

    def test_null_metric_rejected(self):
        conn=Mock();cur=conn.cursor.return_value
        cur.fetchone.side_effect=[(None,),None]
        cur.execute.return_value.fetchone=Mock(return_value=('OlistBusinessAnalysis',))
        cur.description=[('metric',)]
        with self.assertRaises(KPIReconciliationError):read_metrics(conn,'source')
        cur.close.assert_called_once()

    def test_invalid_role_rejected_before_cursor(self):
        conn=Mock()
        with self.assertRaises(ValueError):read_metrics(conn,'invalid')
        conn.cursor.assert_not_called()

if __name__=='__main__':unittest.main()
