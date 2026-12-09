"""Bounded historical order-cohort replay on the verified full Olist baseline.

Not CDC, not an initial partial warehouse build. Reference data is fixed. One
writer only. All staging and fact changes share a caller-owned transaction.
"""
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from time import perf_counter
from .audit import Audit
from .config import SOURCE_DATABASE
from .source_contract import TABLES
from .staging import insert_sql
from .quality import require_target, verify_full_snapshot, evaluate_quality
from .dimensions import scalar, affected, apply_dimensions
from .facts import FACTS, FactResult, cols, statements, reconcile_facts
from .reconciliation import compare_kpis, require_match, SCOPE
from .pipeline import PipelineError, BlockingQualityError, STAGES

COHORT_TABLES = ('orders', 'order_items', 'order_payments', 'order_reviews')
BATCH_SCOPE = 'INCREMENTAL_COHORT_PRECOMMIT'
GLOBAL_SCOPE = 'STAGING_FACT_PRECOMMIT'
MIN_DATE = date(2016, 9, 4)
MAX_END = date(2018, 10, 18)


@dataclass(frozen=True)
class Window:
    start: date
    end: date

    def __post_init__(self):
        if type(self.start) is not date or type(self.end) is not date:
            raise ValueError('Use calendar dates, not timestamps.')
        if not MIN_DATE <= self.start < self.end <= MAX_END:
            raise ValueError('Bounds must be within the fixed source purchase-date window.')
        if self.end - self.start > timedelta(days=31):
            raise ValueError('Replay windows are limited to 31 days.')

    @property
    def params(self):
        return datetime.combine(self.start, time.min), datetime.combine(self.end, time.min)


@dataclass(frozen=True)
class ReplayResult:
    run_id: int
    window: Window
    staging: tuple
    facts: tuple
    removed: tuple
    warnings: int
    comparisons: int
    elapsed_seconds: float


def source_relation(table):
    if table not in COHORT_TABLES:
        raise ValueError('Unsupported cohort table.')
    return (f'FROM core.[{table}] x WHERE EXISTS (SELECT 1 FROM core.orders o '
            'WHERE o.order_id=x.order_id AND o.order_purchase_timestamp>=? AND o.order_purchase_timestamp<?)')


def target_relation(table):
    if table not in COHORT_TABLES and table not in {f.name for f in FACTS}:
        raise ValueError('Unsupported cohort table.')
    schema = 'stg' if table in COHORT_TABLES else 'dw'
    return f'FROM {schema}.[{table}] x WHERE EXISTS (SELECT 1 FROM #replay_orders b WHERE b.order_id=x.order_id)'


def prepare_cohort(target, window):
    cur = target.cursor()
    try:
        # Create temp table in an unparameterized batch so it survives ODBC statement scope.
        cur.execute('SELECT TOP (0) order_id INTO #replay_orders FROM stg.orders;')
        cur.execute('INSERT #replay_orders SELECT order_id FROM stg.orders WHERE order_purchase_timestamp>=? AND order_purchase_timestamp<?;', *window.params)
        cur.execute('CREATE UNIQUE CLUSTERED INDEX IX_replay_order ON #replay_orders(order_id);')
        return scalar(cur, 'SELECT COUNT_BIG(*) FROM #replay_orders;')
    finally:
        cur.close()


def refresh_cohort(source, target, window, batch_size):
    """Replace only rows associated with selected orders; never commit."""
    if type(batch_size) is not int or not 1 <= batch_size <= 100000:
        raise ValueError('Invalid batch size.')
    sc, tc = source.cursor(), target.cursor()
    try:
        # Remove child rows before order rows. Staging has no FK constraints.
        for table in reversed(COHORT_TABLES):
            tc.execute('DELETE x ' + target_relation(table) + ';')
        results = []
        for table in COHORT_TABLES:
            relation = source_relation(table)
            expected = sc.execute('SELECT COUNT_BIG(*) ' + relation, *window.params).fetchone()[0]
            fields = TABLES[table].columns
            sc.execute('SELECT ' + cols(fields, 'x') + ' ' + relation, *window.params)
            if tuple(d[0] for d in sc.description) != fields:
                raise RuntimeError(f'Column contract mismatch: {table}.')
            n = 0
            while rows := sc.fetchmany(batch_size):
                tc.executemany(insert_sql(table), [tuple(r) for r in rows])
                n += len(rows)
            actual = scalar(tc, 'SELECT COUNT_BIG(*) ' + target_relation(table))
            if expected != n or n != actual:
                raise RuntimeError(f'Cohort count mismatch {table}: {expected}/{n}/{actual}.')
            results.append((table, expected, actual))
        # Verify actual order set and bounds (all source orders were loaded).
        if scalar(tc, 'SELECT COUNT_BIG(*) FROM #replay_orders b WHERE NOT EXISTS (SELECT 1 FROM stg.orders o WHERE o.order_id=b.order_id);'):
            raise RuntimeError('Existing order cohort does not match source.')
        actual = tc.execute('SELECT COUNT_BIG(*) FROM stg.orders WHERE order_purchase_timestamp>=? AND order_purchase_timestamp<?;', *window.params).fetchone()[0]
        if actual != results[0][1] or actual != scalar(tc, 'SELECT COUNT_BIG(*) FROM #replay_orders;'):
            raise RuntimeError('Source and target order-window membership differs.')
        return tuple(results)
    finally:
        sc.close()
        tc.close()


def require_full_fact_counts(target):
    cur = target.cursor()
    try:
        for spec in FACTS:
            if scalar(cur, f'SELECT COUNT_BIG(*) FROM dw.[{spec.name}];') != spec.expected:
                raise RuntimeError('Replay requires the populated fixed fact baseline.')
    finally:
        cur.close()


def remove_cohort_facts(target):
    """Simulation only: remove selected facts inside the uncommitted transaction."""
    cur = target.cursor()
    try:
        return tuple((spec.name, affected(cur, 'DELETE x ' + target_relation(spec.name) + ';')) for spec in reversed(FACTS))
    finally:
        cur.close()


def apply_cohort_facts(target):
    """Use existing fact projections and upsert SQL; scope expected rows by order ID."""
    cur = target.cursor()
    try:
        results = []
        for spec in FACTS:
            cur.execute(f'SELECT {cols(spec.columns,"q")} INTO {spec.temp} FROM ({spec.projection}) q '
                        'WHERE EXISTS (SELECT 1 FROM #replay_orders b WHERE b.order_id=q.order_id);')
            expected = scalar(cur, 'SELECT COUNT_BIG(*) ' + target_relation(spec.source_table))
            if scalar(cur, f'SELECT COUNT_BIG(*) FROM {spec.temp};') != expected:
                raise RuntimeError(f'Projection count mismatch: {spec.name}.')
            if spec.name == 'fact_payment' and scalar(cur, f'SELECT COUNT_BIG(*) FROM {spec.temp} WHERE payment_method_key IS NULL;'):
                raise RuntimeError('Unresolved payment method.')
            cur.execute(f'CREATE UNIQUE CLUSTERED INDEX IX_expected_key ON {spec.temp} ({cols(spec.keys)});')
            update, insert = statements(spec)
            updated, inserted = affected(cur, update), affected(cur, insert)
            actual = scalar(cur, 'SELECT COUNT_BIG(*) ' + target_relation(spec.name))
            left = f'SELECT {cols(spec.columns)} FROM {spec.temp}'
            right = f'SELECT {cols(spec.columns,"x")} ' + target_relation(spec.name)
            if actual != expected or any(scalar(cur, f'SELECT COUNT_BIG(*) FROM ({a} EXCEPT {b}) q;') for a,b in ((left,right),(right,left))):
                raise RuntimeError(f'Cohort mapped rows differ: {spec.name}.')
            cur.execute(f'DROP TABLE {spec.temp};')
            results.append(FactResult(spec.name, inserted, updated, actual))
        return tuple(results)
    finally:
        cur.close()


def cohort_money(source, target, window):
    sc, tc = source.cursor(), target.cursor()
    try:
        out = []
        for name, table, fact, column in (
            ('cohort_price','order_items','fact_order_item','price'),
            ('cohort_freight','order_items','fact_order_item','freight_value'),
            ('cohort_payment','order_payments','fact_payment','payment_value')):
            expression = f'SELECT COALESCE(SUM(x.[{column}]),0) '
            left = sc.execute(expression+source_relation(table), *window.params).fetchone()[0]
            staged = scalar(tc, expression+target_relation(table))
            right = scalar(tc, expression+target_relation(fact))
            if left != staged:
                raise RuntimeError(f'Cohort source-to-staging financial mismatch: {name}.')
            out.append((name,left,right))
        return tuple(out)
    finally:
        sc.close()
        tc.close()


def run_incremental(source, target, audit_connection, window, batch_size=2000, *, simulate_missing=False):
    if len({id(source),id(target),id(audit_connection)}) != 3 or source.autocommit is not True or target.autocommit is not False or audit_connection.autocommit is not False:
        raise ValueError('Three separate guarded connections and explicit target/audit transactions required.')
    if not isinstance(window, Window):
        raise ValueError('Validated Window required.')
    if type(batch_size) is not int or not 1 <= batch_size <= 100000:
        raise ValueError('Invalid batch size.')
    require_target(target)
    cur = source.cursor()
    try:
        if scalar(cur,'SELECT DB_NAME();') != SOURCE_DATABASE:
            raise RuntimeError('Incorrect source database context.')
    finally:
        cur.close()
    audit = Audit(audit_connection)
    run_id = audit.start_incremental(*window.params)
    started = perf_counter()
    stage, task = 'STAGING', None
    attempted = committed = False
    removed = ()

    def begin(name):
        nonlocal stage, task
        stage, task = name, None
        task = audit.start_task(run_id,name,'ORDER_COHORT')

    def finish(**counts):
        nonlocal task
        audit.finish_task(task,'SUCCEEDED',**counts)
        task = None

    try:
        begin('STAGING')
        verify_full_snapshot(target)
        require_full_fact_counts(target)
        if not prepare_cohort(target,window):
            raise RuntimeError('Empty cohort; choose a nonempty historical window.')
        staging = refresh_cohort(source,target,window,batch_size)
        finish(extracted=sum(r[1] for r in staging),loaded=sum(r[2] for r in staging),rejected=0)
        begin('QUALITY')
        verify_full_snapshot(target)
        quality = evaluate_quality(target,batch_size)
        audit.findings(run_id,quality)
        if quality.blocking:
            raise BlockingQualityError(f'{quality.blocking} blocking staging findings.')
        finish()
        begin('DIMENSIONS')
        # Full reference validation, no accepted changes to the reference snapshot.
        dims = apply_dimensions(target)
        if any(d.inserted or d.updated for d in dims):
            raise RuntimeError('Reference dimensions changed; use full ETL instead.')
        finish(loaded=0)
        begin('FACTS')
        if simulate_missing:
            removed = remove_cohort_facts(target)
        facts = apply_cohort_facts(target)
        if simulate_missing and (any(f.updated or f.inserted != dict(removed)[f.name] or f.inserted != f.rows for f in facts) or not sum(f.inserted for f in facts)):
            raise RuntimeError('Missing-fact simulation did not restore exact cohort counts.')
        require_full_fact_counts(target)
        finish(loaded=sum(f.inserted+f.updated for f in facts))
        begin('RECONCILIATION')
        stage_checks = tuple((f'{name}_rows',left,right) for name,left,right in staging)
        stage_counts = {name:left for name,left,_ in staging}
        fact_checks = tuple((f'{spec.name}_rows',stage_counts[spec.source_table],f.rows) for spec,f in zip(FACTS,facts))
        cohort_checks = stage_checks + fact_checks + cohort_money(source,target,window)
        audit.reconciliations(run_id,BATCH_SCOPE,cohort_checks)
        require_match(cohort_checks)
        global_checks = tuple((name,value,value) for name,value in reconcile_facts(target))
        audit.reconciliations(run_id,GLOBAL_SCOPE,global_checks)
        kpis = compare_kpis(source,target)
        audit.reconciliations(run_id,SCOPE,kpis)
        require_match(kpis)
        finish()
        # Explicit cleanup for connections which might be reused by caller.
        cur=target.cursor()
        try:
            cur.execute('DROP TABLE #replay_orders;')
        finally:
            cur.close()
        stage='COMMIT'
        attempted=True
        target.commit()
        committed=True
        stage='FINALIZE'
        audit.finish_run(run_id,'SUCCEEDED')
        return ReplayResult(run_id,window,staging,facts,removed,quality.warnings,len(cohort_checks)+len(global_checks)+len(kpis),perf_counter()-started)
    except BaseException as exc:
        problems=[]
        outcome='COMMITTED' if committed else ('UNKNOWN' if attempted else 'ROLLED_BACK')
        if not committed:
            try:
                target.rollback()
            except Exception as err:
                outcome='UNKNOWN'
                problems.append(f'Business rollback: {err}')
            if task is not None:
                try:
                    audit.finish_task(task,'FAILED',error=exc)
                except Exception as err:
                    problems.append(f'Task audit: {err}')
            try:
                audit.finish_run(run_id,'FAILED',error=f'{stage}; business outcome={outcome}; {exc}')
            except Exception as err:
                problems.append(f'Run audit: {err}')
        if isinstance(exc,(KeyboardInterrupt,SystemExit)):
            raise
        raise PipelineError(run_id,stage,outcome,exc,problems) from exc
