"""Offline tests for audit persistence and orchestration boundaries (mock connections)."""
import unittest
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch
from decimal import Decimal
from src.audit import Audit, error_text
from src.pipeline import run_full, PipelineError, BlockingQualityError, STAGES
from src.staging import TableResult, LoadResult
from src.quality import QualityResult, Finding
from src.reconciliation import KPIReconciliationError, SCOPE


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.conn = Mock(autocommit=False)
        self.cur = self.conn.cursor.return_value
        self.cur.execute.return_value.fetchone.return_value = ('OlistEnterpriseDW',)
        self.audit = Audit(self.conn)
        self.cur.fetchone.return_value = (42,)

    def test_start_run_commits(self):
        self.assertEqual(self.audit.start_run(), 42)
        self.conn.commit.assert_called_once()
        self.assertIn('OUTPUT INSERTED.run_id', self.cur.execute.call_args.args[0])

    def test_update_requires_running_row(self):
        self.cur.fetchone.return_value = None
        with self.assertRaisesRegex(RuntimeError,'RUNNING'):
            self.audit.finish_run(42,'SUCCEEDED')
        self.conn.rollback.assert_called_once()
        self.conn.commit.assert_not_called()

    def test_findings_parameterized_and_committed(self):
        finding = Finding('RULE','customers','abc','ERROR','detail','BLOCKED')
        self.audit.findings(42,QualityResult({'RULE':1},(finding,)))
        self.assertEqual(self.cur.executemany.call_args.args[1],[(42,'RULE','customers','abc','ERROR','detail','BLOCKED')])
        self.conn.commit.assert_called_once()

    def test_reconciliation_preserves_decimal(self):
        self.audit.reconciliations(42,'PRECOMMIT',[('price',Decimal('1.23'),Decimal('1.23'))])
        self.assertEqual(self.cur.executemany.call_args.args[1],[(42,'PRECOMMIT','price',Decimal('1.23'),Decimal('1.23'))])

    def test_error_length(self):
        self.assertLessEqual(len(error_text('😀'*4001).encode('utf-16-le')),8000)


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.source=Mock(autocommit=True)
        self.target=Mock(autocommit=False)
        self.audit_conn=Mock(autocommit=False)
        mocks = {
            'Audit':Mock(),
            'refresh_staging':Mock(return_value=LoadResult((TableResult('orders',2,2,2,1),),{'price':Decimal('1.23')},1)),
            'verify_full_snapshot':Mock(),
            'evaluate_quality':Mock(return_value=QualityResult({},())),
            'apply_dimensions':Mock(return_value=(NS(rows=3,inserted=0,updated=0),)),
            'apply_facts':Mock(return_value=(NS(rows=2,inserted=0,updated=0),)),
            'reconcile_facts':Mock(return_value=(('price',Decimal('1.23')),)),
            'inject_duplicate':Mock(),
            'compare_kpis':Mock(return_value=(('kpi',Decimal('1.23'),Decimal('1.23')),)),
        }
        for name,mock in mocks.items():
            p=patch('src.pipeline.'+name,mock);p.start();self.addCleanup(p.stop);setattr(self,name,mock)
        self.audit=self.Audit.return_value
        self.audit.start_run.return_value=42
        self.audit.start_task.side_effect=range(1,10)

    def run_pipeline(self,**kwargs):
        return run_full(self.source,self.target,self.audit_conn,2,**kwargs)

    def test_success(self):
        result=self.run_pipeline()
        self.assertEqual(result.run_id,42)
        self.refresh_staging.assert_called_once_with(self.source,self.target,2,commit=False)
        self.assertEqual([c.args[1] for c in self.audit.start_task.call_args_list],list(STAGES))
        self.target.commit.assert_called_once()
        self.target.rollback.assert_not_called()
        self.audit.finish_run.assert_called_once_with(42,'SUCCEEDED')
        self.assertEqual(self.audit.reconciliations.call_count,3)

    def test_kpi_mismatch_persisted_before_rollback(self):
        values=(('kpi',Decimal('1.23'),Decimal('2.34')),)
        self.compare_kpis.return_value=values
        with self.assertRaises(PipelineError) as cm: self.run_pipeline()
        self.assertIsInstance(cm.exception.cause,KPIReconciliationError)
        self.assertEqual(cm.exception.stage,'RECONCILIATION')
        self.assertEqual(cm.exception.outcome,'ROLLED_BACK')
        self.audit.reconciliations.assert_called_with(42,SCOPE,values)
        self.target.rollback.assert_called_once()
        self.target.commit.assert_not_called()

    def test_quality_failure(self):
        f=Finding('DQ-DUP-01','customers','a','ERROR','duplicate','BLOCKED')
        quality=QualityResult({'DQ-DUP-01':1},(f,))
        self.evaluate_quality.return_value=quality
        with self.assertRaises(PipelineError) as cm: self.run_pipeline(test_duplicate=True)
        self.assertIsInstance(cm.exception.cause,BlockingQualityError)
        self.assertEqual(cm.exception.outcome,'ROLLED_BACK')
        self.inject_duplicate.assert_called_once_with(self.target)
        self.audit.findings.assert_called_once_with(42,quality)
        self.apply_dimensions.assert_not_called()
        self.apply_facts.assert_not_called()
        self.target.rollback.assert_called_once()
        self.target.commit.assert_not_called()
        self.assertEqual(self.audit.finish_run.call_args.args[1],'FAILED')

    def test_fact_failure_rolls_back_all(self):
        self.apply_facts.side_effect=RuntimeError('fact failure')
        with self.assertRaises(PipelineError) as cm: self.run_pipeline()
        self.assertEqual(cm.exception.stage,'FACTS')
        self.target.rollback.assert_called_once()
        self.target.commit.assert_not_called()
        self.reconcile_facts.assert_not_called()

    def test_commit_uncertainty(self):
        self.target.commit.side_effect=RuntimeError('connection lost')
        with self.assertRaises(PipelineError) as cm: self.run_pipeline()
        self.assertEqual(cm.exception.outcome,'UNKNOWN')
        self.target.rollback.assert_called_once()
        self.assertIn('UNKNOWN',self.audit.finish_run.call_args.kwargs['error'])

    def test_audit_finalize_failure_after_commit(self):
        self.audit.finish_run.side_effect=RuntimeError('audit unavailable')
        with self.assertRaises(PipelineError) as cm: self.run_pipeline()
        self.assertEqual(cm.exception.outcome,'COMMITTED')
        self.target.rollback.assert_not_called()
        self.audit.finish_run.assert_called_once_with(42,'SUCCEEDED')

    def test_shared_connection_rejected(self):
        with self.assertRaises(ValueError): run_full(self.source,self.target,self.target,2)
        self.Audit.assert_not_called()

    def test_missing_injection_detection_refuses_publish(self):
        with self.assertRaises(PipelineError) as cm: self.run_pipeline(test_duplicate=True)
        self.assertIn('not detected',str(cm.exception))
        self.target.commit.assert_not_called()
        self.target.rollback.assert_called_once()

    def test_audit_failure_precommit(self):
        self.audit.findings.side_effect=RuntimeError('audit unavailable')
        with self.assertRaises(PipelineError): self.run_pipeline()
        self.target.rollback.assert_called_once()
        self.target.commit.assert_not_called()


if __name__=='__main__': unittest.main()
