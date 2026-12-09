import unittest
from datetime import datetime
from unittest.mock import patch
from src.check_acceptance import validate_evidence, check_projection, check_evidence, STAGING_SCOPE, GLOBAL_SCOPE, BATCH_SCOPE, SCOPE, STAGES

class AcceptanceTests(unittest.TestCase):
    def full(self):
        return [('FULL',None,None,'SUCCEEDED',datetime(2026,12,9),None),
                [(s,'SUCCEEDED','FULL_SNAPSHOT',0) for s in STAGES],
                {'WARNING':1128},{STAGING_SCOPE:(12,12),GLOBAL_SCOPE:(7,7),SCOPE:(34,34)}]
    def test_full_success(self):
        validate_evidence('enhanced',*self.full())
    def test_incorrect_run_status(self):
        a=self.full(); a[0]=(*a[0][:3],'FAILED',*a[0][4:])
        with self.assertRaises(RuntimeError): validate_evidence('enhanced',*a)
    def test_missing_task(self):
        a=self.full(); a[1].pop()
        with self.assertRaises(RuntimeError): validate_evidence('enhanced',*a)
    def test_unexpected_dq(self):
        a=self.full(); a[2]['ERROR']=1
        with self.assertRaises(RuntimeError): validate_evidence('enhanced',*a)
    def test_missing_reconciliation(self):
        a=self.full(); a[3][SCOPE]=(34,33)
        with self.assertRaises(RuntimeError): validate_evidence('enhanced',*a)
    def test_incremental_restoration(self):
        run=('INCREMENTAL',datetime(2018,2,1),datetime(2018,3,1),'SUCCEEDED',datetime(2026,12,9),None)
        tasks=[(s,'SUCCEEDED','ORDER_COHORT',21352 if s=='FACTS' else 0) for s in STAGES]
        recs={BATCH_SCOPE:(10,10),GLOBAL_SCOPE:(7,7),SCOPE:(34,34)}
        validate_evidence('restoration',run,tasks,{'WARNING':1128},recs)
        with self.assertRaises(RuntimeError): validate_evidence('february',run,tasks,{'WARNING':1128},recs)
    def test_duplicate_evidence(self):
        run=('FULL',None,None,'FAILED',datetime(2026,12,9),'QUALITY; business outcome=ROLLED_BACK')
        tasks=[('STAGING','SUCCEEDED','FULL_SNAPSHOT',569774),('QUALITY','FAILED','FULL_SNAPSHOT',None)]
        validate_evidence('duplicate',run,tasks,{'WARNING':1128,'ERROR':1},{STAGING_SCOPE:(12,12)})
    def test_kpi_failure(self):
        a=self.full(); a[0]=('FULL',None,None,'FAILED',datetime(2026,12,9),'RECONCILIATION; ROLLED_BACK')
        a[1][-1]=('RECONCILIATION','FAILED','FULL_SNAPSHOT',None); a[3][SCOPE]=(34,32)
        validate_evidence('kpi_failure',*a)
    @patch('src.check_acceptance.scalar',side_effect=[5,5,0,0])
    def test_projection_success(self, scalar):
        check_projection(None,'test','SELECT x FROM a','SELECT x FROM b',5)
        self.assertEqual(scalar.call_count,4)
    @patch('src.check_acceptance.scalar',side_effect=[5,5,1])
    def test_projection_difference(self, scalar):
        with self.assertRaises(RuntimeError): check_projection(None,'test','SELECT x FROM a','SELECT x FROM b',5)
    def test_duplicate_evidence_ids(self):
        with self.assertRaises(RuntimeError): check_evidence(None,[2]*8)
