"""Full-snapshot ETL orchestration with separate durable operational logging."""
from dataclasses import dataclass
from time import perf_counter
from .audit import Audit
from .staging import refresh_staging
from .quality import verify_full_snapshot, evaluate_quality
from .dimensions import apply_dimensions
from .facts import apply_facts, reconcile_facts
from .source_contract import TABLES
from .reconciliation import compare_kpis, require_match, SCOPE

STAGES = ('STAGING', 'QUALITY', 'DIMENSIONS', 'FACTS', 'RECONCILIATION')


class BlockingQualityError(RuntimeError):
    pass


class PipelineError(RuntimeError):
    def __init__(self, run_id, stage, outcome, cause, audit_errors=()):
        self.run_id, self.stage, self.outcome, self.cause = run_id, stage, outcome, cause
        self.audit_errors = tuple(audit_errors)
        super().__init__(f'Run {run_id}, stage {stage}, business outcome={outcome}: {cause}'
                         + (f'; audit errors: {self.audit_errors}' if self.audit_errors else ''))


@dataclass(frozen=True)
class PipelineResult:
    run_id: int
    staging_rows: int
    warnings: int
    dimension_rows: int
    dimension_inserts: int
    dimension_updates: int
    fact_rows: int
    fact_inserts: int
    fact_updates: int
    elapsed_seconds: float


def inject_duplicate(connection):
    """Only called by the explicit rollback self-test; never commits."""
    cols = ', '.join(f'[{c}]' for c in TABLES['customers'].columns)
    cursor = connection.cursor()
    try:
        cursor.execute(f'INSERT stg.customers ({cols}) SELECT TOP (1) {cols} FROM stg.customers ORDER BY customer_id;')
    finally:
        cursor.close()


def run_full(source, target, audit_connection, batch_size=2000, *, test_duplicate=False, test_kpi_mismatch=False):
    """Publish staging, dimensions and facts together; log independently.

    Requires three distinct guarded connections, fixed source, no other writers.
    Task success describes completed processing, not a durable data commit.
    Run success is recorded only after the business commit returns successfully.
    """
    if len({id(source), id(target), id(audit_connection)}) != 3:
        raise ValueError('Three distinct connections are required.')
    if source.autocommit is not True or target.autocommit is not False or audit_connection.autocommit is not False:
        raise ValueError('Incorrect connection transaction modes.')
    if test_duplicate and test_kpi_mismatch:
        raise ValueError('Select only one failure injection.')
    audit = Audit(audit_connection)
    started = perf_counter()
    run_id = audit.start_run()
    stage, task_id = 'STAGING', None
    commit_attempted = committed = False

    def begin(name):
        nonlocal stage, task_id
        stage, task_id = name, None
        task_id = audit.start_task(run_id, name)

    def finish(**counts):
        nonlocal task_id
        audit.finish_task(task_id, 'SUCCEEDED', **counts)
        task_id = None

    try:
        begin('STAGING')
        staged = refresh_staging(source, target, batch_size, commit=False)
        staging_rows = sum(r.staged_rows for r in staged.tables)
        audit.reconciliations(run_id, 'SOURCE_STAGING_PRECOMMIT',
                              [(r.table + '_rows', r.source_rows, r.staged_rows) for r in staged.tables]
                              + [(name, value, value) for name,value in staged.financial_totals.items()])
        finish(extracted=sum(r.extracted_rows for r in staged.tables), loaded=staging_rows, rejected=0)
        begin('QUALITY')
        verify_full_snapshot(target)
        if test_duplicate:
            inject_duplicate(target)
        quality = evaluate_quality(target, batch_size)
        audit.findings(run_id, quality)
        if quality.blocking:
            raise BlockingQualityError(f'{quality.blocking} blocking staging findings.')
        if test_duplicate:
            raise RuntimeError('Synthetic duplicate was not detected; refusing to publish.')
        finish()
        begin('DIMENSIONS')
        dims = apply_dimensions(target)
        di, du = sum(r.inserted for r in dims), sum(r.updated for r in dims)
        finish(loaded=di+du)
        begin('FACTS')
        facts = apply_facts(target)
        fi, fu = sum(r.inserted for r in facts), sum(r.updated for r in facts)
        finish(loaded=fi+fu)
        begin('RECONCILIATION')
        metrics = reconcile_facts(target)
        audit.reconciliations(run_id, 'STAGING_FACT_PRECOMMIT', [(name,value,value) for name,value in metrics])
        if test_kpi_mismatch:
            # Deliberately corrupt one derived flag after normal fact controls.
            # This changes an exact count, even if a rounded rate is unchanged.
            cursor = target.cursor()
            try:
                cursor.execute("""WITH candidate AS (SELECT TOP (1) on_time_flag
                    FROM dw.fact_order WHERE on_time_flag=1 ORDER BY order_id)
                    UPDATE candidate SET on_time_flag=0;""")
            finally:
                cursor.close()
        comparisons = compare_kpis(source, target)
        audit.reconciliations(run_id, SCOPE, comparisons)
        require_match(comparisons)
        if test_kpi_mismatch:
            raise RuntimeError('Synthetic KPI mismatch not detected; refusing to publish.')
        finish()
        stage = 'COMMIT'
        commit_attempted = True
        target.commit()
        committed = True
        stage = 'FINALIZE'
        audit.finish_run(run_id, 'SUCCEEDED')
        return PipelineResult(run_id, staging_rows, quality.warnings, sum(r.rows for r in dims), di, du,
                              sum(r.rows for r in facts), fi, fu, perf_counter()-started)
    except BaseException as exc:
        problems = []
        outcome = 'COMMITTED' if committed else ('UNKNOWN' if commit_attempted else 'ROLLED_BACK')
        if not committed:
            try:
                target.rollback()
            except Exception as rb:
                outcome = 'UNKNOWN'
                problems.append(f'Business rollback: {rb}')
        # A failure finalizing a committed run is NOT a failed data transaction.
        # Leave its audit state for inspection rather than overwrite a possibly committed success.
        if not committed:
            if task_id is not None:
                try:
                    audit.finish_task(task_id, 'FAILED', error=exc)
                except Exception as e:
                    problems.append(f'Task audit: {e}')
            try:
                audit.finish_run(run_id, 'FAILED', error=f'{stage}; business outcome={outcome}; {exc}')
            except Exception as e:
                problems.append(f'Run audit: {e}')
        if isinstance(exc, (KeyboardInterrupt, SystemExit)):
            raise
        raise PipelineError(run_id, stage, outcome, exc, problems) from exc
