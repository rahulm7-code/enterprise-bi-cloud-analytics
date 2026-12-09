"""Offline contract and orchestration tests; SQL semantics require live execution."""
import unittest
from datetime import date, datetime
from decimal import Decimal
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch
from src.audit import Audit
from src.incremental import (Window, source_relation, target_relation, COHORT_TABLES,
    run_incremental, BATCH_SCOPE, GLOBAL_SCOPE)
from src.facts import FACTS, FactResult
from src.pipeline import PipelineError, STAGES, BlockingQualityError
from src.reconciliation import SCOPE, KPIReconciliationError


class WindowTests(unittest.TestCase):
    def test_half_open_boundaries(self):
        a=Window(date(2018,1,1),date(2018,2,1))
        b=Window(date(2018,2,1),date(2018,3,1))
        self.assertEqual(a.params[1],b.params[0])
        self.assertEqual(a.params[0],datetime(2018,1,1))
        for table in COHORT_TABLES:
            self.assertIn('order_purchase_timestamp>=? AND o.order_purchase_timestamp<?',source_relation(table))
            self.assertIn('o.order_id=x.order_id',source_relation(table))

    def test_invalid_bounds(self):
        for a,b in [(date(2018,2,1),date(2018,2,1)),(date(2018,3,1),date(2018,2,1)),(date(2015,1,1),date(2015,1,2)),(date(2018,10,17),date(2018,10,19)),(date(2018,1,1),date(2018,3,1)),(datetime(2018,1,1),date(2018,1,2))]:
            with self.subTest(a=a,b=b),self.assertRaises(ValueError): Window(a,b)

    def test_allowlisted_scope(self):
        for name in ('customers','products','audit.etl_run','orders; DROP TABLE x'):
            with self.assertRaises(ValueError): source_relation(name)
            with self.assertRaises(ValueError): target_relation(name)
        for f in FACTS:
            self.assertIn('#replay_orders',target_relation(f.name))

    def test_incremental_audit_bounds(self):
        c=Mock(autocommit=False)
        cur=c.cursor.return_value
        cur.execute.return_value.fetchone.return_value=('OlistEnterpriseDW',)
        audit=Audit(c)
        cur.fetchone.return_value=(7,)
        w=Window(date(2018,1,1),date(2018,2,1))
        self.assertEqual(audit.start_incremental(*w.params),7)
        self.assertIn("'INCREMENTAL',?,?",cur.execute.call_args.args[0])
        self.assertEqual(cur.execute.call_args.args[1:],w.params)
        c.commit.assert_called_once()


class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.source=Mock(autocommit=True)
        self.target=Mock(autocommit=False)
        self.audit_conn=Mock(autocommit=False)
        self.w=Window(date(2018,1,1),date(2018,2,1))
        self.staging=tuple((name,2,2) for name in COHORT_TABLES)
        self.facts=tuple(FactResult(f.name,0,0,2) for f in FACTS)
        values={
            'require_target':None,'scalar':'OlistBusinessAnalysis','verify_full_snapshot':None,'require_full_fact_counts':None,
            'prepare_cohort':2,'refresh_cohort':self.staging,'evaluate_quality':NS(blocking=0,warnings=1),
            'apply_dimensions':(NS(inserted=0,updated=0),),'apply_cohort_facts':self.facts,
            'remove_cohort_facts':tuple((f.name,2) for f in FACTS),
            'cohort_money':tuple((f'm{i}',Decimal('1.23'),Decimal('1.23')) for i in range(3)),
            'reconcile_facts':tuple((f'g{i}',i) for i in range(7)),
            'compare_kpis':tuple((f'k{i}',i,i) for i in range(34)),
            'Audit':None,
        }
        for name,value in values.items():
            p=patch('src.incremental.'+name); m=p.start();self.addCleanup(p.stop);m.return_value=value;setattr(self,name,m)
        self.Audit.return_value=Mock()
        self.audit=self.Audit.return_value
        self.audit.start_incremental.return_value=7
        self.audit.start_task.side_effect=range(1,6)

    def run_replay(self,**kwargs):
        return run_incremental(self.source,self.target,self.audit_conn,self.w,2,**kwargs)

    def test_success(self):
        result=self.run_replay()
        self.assertEqual(result.comparisons,51)
        self.assertEqual(result.run_id,7)
        self.audit.start_incremental.assert_called_once_with(*self.w.params)
        self.assertEqual([c.args[1] for c in self.audit.start_task.call_args_list],list(STAGES))
        self.assertEqual([c.args[1] for c in self.audit.reconciliations.call_args_list],[BATCH_SCOPE,GLOBAL_SCOPE,SCOPE])
        self.target.commit.assert_called_once()
        self.target.rollback.assert_not_called()
        self.audit.finish_run.assert_called_once_with(7,'SUCCEEDED')
        self.remove_cohort_facts.assert_not_called()

    def test_simulated_missing(self):
        self.apply_cohort_facts.return_value=tuple(FactResult(f.name,2,0,2) for f in FACTS)
        r=self.run_replay(simulate_missing=True)
        self.assertEqual(sum(f.inserted for f in r.facts),6)
        self.remove_cohort_facts.assert_called_once_with(self.target)
        self.target.commit.assert_called_once()

    def test_simulation_mismatch_rolls_back(self):
        with self.assertRaises(PipelineError) as cm: self.run_replay(simulate_missing=True)
        self.assertEqual(cm.exception.outcome,'ROLLED_BACK')
        self.target.commit.assert_not_called();self.target.rollback.assert_called_once()

    def test_quality_gate(self):
        self.evaluate_quality.return_value=NS(blocking=1,warnings=1)
        with self.assertRaises(PipelineError) as cm: self.run_replay()
        self.assertIsInstance(cm.exception.cause,BlockingQualityError)
        self.apply_cohort_facts.assert_not_called();self.target.rollback.assert_called_once()

    def test_reference_change_blocks(self):
        self.apply_dimensions.return_value=(NS(inserted=0,updated=1),)
        with self.assertRaises(PipelineError) as cm: self.run_replay()
        self.assertEqual(cm.exception.stage,'DIMENSIONS')
        self.apply_cohort_facts.assert_not_called();self.target.rollback.assert_called_once()

    def test_kpi_mismatch_persisted(self):
        self.compare_kpis.return_value=(('k',1,2),)
        with self.assertRaises(PipelineError) as cm: self.run_replay()
        self.assertIsInstance(cm.exception.cause,KPIReconciliationError)
        self.audit.reconciliations.assert_called_with(7,SCOPE,(('k',1,2),))
        self.target.rollback.assert_called_once();self.target.commit.assert_not_called()

    def test_commit_uncertainty(self):
        self.target.commit.side_effect=RuntimeError('connection lost')
        with self.assertRaises(PipelineError) as cm: self.run_replay()
        self.assertEqual(cm.exception.outcome,'UNKNOWN')
        self.target.rollback.assert_called_once()

    def test_empty_cohort(self):
        self.prepare_cohort.return_value=0
        with self.assertRaises(PipelineError): self.run_replay()
        self.refresh_cohort.assert_not_called();self.target.rollback.assert_called_once()

    def test_shared_connection_rejected(self):
        with self.assertRaises(ValueError): run_incremental(self.source,self.target,self.target,self.w,2)
        self.Audit.assert_not_called()


if __name__=='__main__': unittest.main()
