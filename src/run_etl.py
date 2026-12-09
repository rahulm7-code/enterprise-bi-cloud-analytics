"""Run full ETL; optional deliberate failure and successful recovery on populated warehouse."""
import argparse
from .config import load_settings
from .db import database_connection
from .pipeline import run_full, PipelineError, BlockingQualityError, STAGES
from .quality import verify_full_snapshot, evaluate_quality
from .facts import reconcile_facts
from .dimensions import DIMENSIONS
from .staging import _financial_totals
from .reconciliation import KPI_COUNT, SCOPE, compare_kpis, require_match, KPIReconciliationError


def execute(settings, *, test_duplicate=False, test_kpi_mismatch=False):
    with database_connection(settings, 'source') as source, \
         database_connection(settings, 'target') as target, \
         database_connection(settings, 'target') as audit:
        return run_full(source, target, audit, settings.batch_size, test_duplicate=test_duplicate, test_kpi_mismatch=test_kpi_mismatch)


def audit_state(settings, run_id, *, failed=False, warnings=None):
    with database_connection(settings, 'target') as conn:
        cur = conn.cursor()
        try:
            row = cur.execute('SELECT status, ended_at_utc, error_message FROM audit.etl_run WHERE run_id=?;', run_id).fetchone()
            tasks = tuple(tuple(r) for r in cur.execute('SELECT stage_name,status FROM audit.etl_task WHERE run_id=? ORDER BY task_id;', run_id).fetchall())
            issues = dict(cur.execute('SELECT severity,COUNT_BIG(*) FROM dq.data_quality_issue WHERE run_id=? GROUP BY severity;', run_id).fetchall())
            dup = cur.execute("SELECT COUNT_BIG(*) FROM dq.data_quality_issue WHERE run_id=? AND rule_id='DQ-DUP-01' AND severity='ERROR' AND disposition='BLOCKED';", run_id).fetchone()[0]
            rec = cur.execute('SELECT COUNT_BIG(*), COALESCE(SUM(CONVERT(bigint,is_pass)),0) FROM dq.reconciliation_result WHERE run_id=?;', run_id).fetchone()
            expected_tasks = (('STAGING','SUCCEEDED'), ('QUALITY','FAILED')) if failed else tuple((s,'SUCCEEDED') for s in STAGES)
            expected_recs = 12 if failed else 19 + KPI_COUNT
            kpi_rec = cur.execute('SELECT COUNT_BIG(*), COALESCE(SUM(CONVERT(bigint,is_pass)),0) FROM dq.reconciliation_result WHERE run_id=? AND comparison_scope=?;', run_id, SCOPE).fetchone()
            expected_kpis = 0 if failed else KPI_COUNT
            if (row is None or row[0] != ('FAILED' if failed else 'SUCCEEDED') or row[1] is None
                or (failed and (not row[2] or 'ROLLED_BACK' not in row[2])) or (not failed and row[2] is not None)
                or tasks != expected_tasks or tuple(rec) != (expected_recs,expected_recs)
                or tuple(kpi_rec) != (expected_kpis,expected_kpis)
                or issues.get('ERROR',0) != int(failed) or dup != int(failed)
                or (warnings is not None and issues.get('WARNING',0) != warnings)):
                raise RuntimeError(f'Audit verification failed for run {run_id}: {row}, {tasks}, {issues}, {rec}.')
            print(f'Run {run_id}: {row[0]}; tasks={len(tasks)}; DQ errors={issues.get("ERROR",0)}; warnings={issues.get("WARNING",0)}; passed reconciliations={rec[1]}/{rec[0]}')
            print(f'PASS: Durable operational records verified for run {run_id}.')
        finally:
            cur.close()


def snapshot(settings):
    """Read-only baseline signature for the controlled duplicate rollback test."""
    with database_connection(settings, 'target') as conn:
        verify_full_snapshot(conn)
        quality = evaluate_quality(conn, settings.batch_size)
        if quality.blocking:
            raise RuntimeError('Self-test requires a clean blocking-rule baseline.')
        metrics = reconcile_facts(conn)
        cur = conn.cursor()
        try:
            names = ('dim_date', *(s.name for s in DIMENSIONS), 'fact_order', 'fact_order_item', 'fact_payment')
            counts = tuple(cur.execute(f'SELECT COUNT_BIG(*) FROM dw.[{name}];').fetchone()[0] for name in names)
            if counts != (1827,99441,32951,3095,8,6,99441,112650,103886):
                raise RuntimeError(f'Self-test requires fully populated warehouse; got {counts}.')
        finally:
            cur.close()
        return (counts, _financial_totals(conn,'stg'), metrics, quality.counts)


def report(settings, result):
    print(f'Run ID: {result.run_id}')
    print(f'Staging rows: {result.staging_rows}; warning findings: {result.warnings}')
    print(f'Dimension rows: {result.dimension_rows}; inserted={result.dimension_inserts}; updated={result.dimension_updates}')
    print(f'Fact rows: {result.fact_rows}; inserted={result.fact_inserts}; updated={result.fact_updates}')
    print(f'Elapsed seconds: {result.elapsed_seconds:.2f}')
    audit_state(settings, result.run_id, warnings=result.warnings)
    print('PASS: Full ETL committed and audit history verified.')


def self_test(settings):
    before = snapshot(settings)
    try:
        execute(settings, test_duplicate=True)
    except PipelineError as exc:
        if (not isinstance(exc.cause, BlockingQualityError) or exc.stage != 'QUALITY'
            or exc.outcome != 'ROLLED_BACK' or exc.audit_errors):
            raise
        print(f'Expected injected failure: {exc}')
        audit_state(settings, exc.run_id, failed=True)
    else:
        raise RuntimeError('Expected controlled blocking failure.')
    if snapshot(settings) != before:
        raise RuntimeError('Rollback baseline differs; investigate before replay.')
    print('PASS: Failed run preserved audit evidence and restored staging counts, financial totals, DQ counts and warehouse metrics.')
    result = execute(settings)
    report(settings, result)
    if any((result.dimension_inserts,result.dimension_updates,result.fact_inserts,result.fact_updates)) or snapshot(settings) != before:
        raise RuntimeError('Recovery replay changed the expected baseline.')
    print('PASS: Recovery replay succeeded with zero dimension/fact inserts and updates.')


def kpi_self_test(settings):
    def baseline():
        with database_connection(settings,'source') as source, database_connection(settings,'target') as target:
            result=compare_kpis(source,target)
            require_match(result)
            return result
    before=baseline()
    try:
        execute(settings,test_kpi_mismatch=True)
    except PipelineError as exc:
        if not isinstance(exc.cause,KPIReconciliationError) or exc.stage!='RECONCILIATION' or exc.outcome!='ROLLED_BACK' or exc.audit_errors:
            raise
        run_id=exc.run_id
        print(f'Expected injected KPI failure: {exc}')
    else:
        raise RuntimeError('Expected controlled KPI mismatch.')
    with database_connection(settings,'target') as conn:
        cur=conn.cursor()
        try:
            row=cur.execute('SELECT status,error_message FROM audit.etl_run WHERE run_id=?;',run_id).fetchone()
            task=cur.execute("SELECT status FROM audit.etl_task WHERE run_id=? AND stage_name='RECONCILIATION';",run_id).fetchone()
            counts=cur.execute('SELECT COUNT_BIG(*),SUM(CONVERT(bigint,is_pass)) FROM dq.reconciliation_result WHERE run_id=? AND comparison_scope=?;',run_id,SCOPE).fetchone()
            flag=cur.execute("SELECT source_value,target_value,is_pass FROM dq.reconciliation_result WHERE run_id=? AND comparison_scope=? AND metric_name='on_time_orders';",run_id,SCOPE).fetchone()
            if (not row or row[0]!='FAILED' or 'ROLLED_BACK' not in (row[1] or '') or not task or task[0]!='FAILED'
                or counts[0]!=KPI_COUNT or counts[1]>=KPI_COUNT or not flag or flag[1]!=flag[0]-1 or flag[2]):
                raise RuntimeError('KPI failure audit verification failed.')
            print(f'Run {run_id}: FAILED; KPI reconciliations passed={counts[1]}/{counts[0]}; on_time_orders variance=-1.')
        finally:
            cur.close()
    if baseline()!=before:
        raise RuntimeError('Post-rollback KPI baseline differs.')
    print('PASS: KPI mismatch persisted, publication blocked, original KPI baseline restored.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config')
    group=parser.add_mutually_exclusive_group()
    group.add_argument('--kpi-self-test', action='store_true', help='Inject a derived KPI mismatch and verify durable failure evidence and rollback.')
    group.add_argument('--self-test', action='store_true', help='Run a deliberate duplicate failure followed by a clean full replay; requires populated baseline.')
    args = parser.parse_args()
    settings = load_settings(args.config)
    if args.kpi_self_test:
        kpi_self_test(settings)
    elif args.self_test:
        self_test(settings)
    else:
        report(settings, execute(settings))


if __name__ == '__main__':
    main()
