"""Read-only post-load acceptance of the fixed Olist warehouse and selected audit evidence."""
import argparse
from datetime import datetime
from decimal import Decimal
from .config import load_settings
from .db import database_connection
from .source_contract import TABLES
from .extract import count_rows
from .staging import _financial_totals
from .quality import verify_full_snapshot, evaluate_quality
from .dimensions import DIMENSIONS, validate_seeds, scalar
from .facts import FACTS, cols, reconcile_facts
from .reconciliation import compare_kpis, require_match, SCOPE
from .pipeline import STAGES
from .incremental import BATCH_SCOPE, GLOBAL_SCOPE

MONEY = dict(item_price=Decimal('13591643.70'), item_freight=Decimal('2251909.54'), payment_value=Decimal('16008872.12'))
# Chronological evidence roles: full, duplicate failure, recovery, enhanced full,
# KPI failure, January, February restoration, February replay. IDs are supplied by caller.
ROLES = ('full','duplicate','recovery','enhanced','kpi_failure','january','restoration','february')
STAGING_SCOPE = 'SOURCE_STAGING_PRECOMMIT'


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def check_projection(cursor, name, expected, actual, count):
    """Compare mapped sets in both directions; target keys and DQ protect uniqueness."""
    for label, sql in [('projected', expected), ('actual', actual)]:
        require(scalar(cursor, f'SELECT COUNT_BIG(*) FROM ({sql}) q;') == count, f'{name}: {label} count mismatch')
    for left, right in [(expected, actual), (actual, expected)]:
        require(scalar(cursor, f'SELECT COUNT_BIG(*) FROM ({left} EXCEPT {right}) q;') == 0, f'{name}: mapped set mismatch')


def check_business(source, target, batch_size):
    verify_full_snapshot(target)
    for name, spec in TABLES.items():
        require(count_rows(source,name)==spec.baseline_rows, f'Source count mismatch: {name}')
    require(_financial_totals(source,'core')==_financial_totals(target,'stg')==MONEY, 'Source/staging financial baseline mismatch')
    print('PASS: Nine source/staging counts (569774 rows) and three financial totals.')
    quality=evaluate_quality(target,batch_size)
    require(len(quality.counts)==43 and quality.blocking==0 and quality.warnings==1128, 'Unexpected fixed-snapshot quality result')
    print('PASS: 43 quality rules; 0 blocking findings; 1128 warning hits.')
    cur=target.cursor()
    try:
        inventory=tuple(tuple(r) for r in cur.execute("""SELECT s.name,COUNT(DISTINCT t.object_id),COUNT(c.column_id)
            FROM sys.tables t JOIN sys.schemas s ON s.schema_id=t.schema_id JOIN sys.columns c ON c.object_id=t.object_id
            WHERE s.name IN ('stg','dw','audit','dq') GROUP BY s.name ORDER BY s.name;""").fetchall())
        require(inventory==(('audit',2,19),('dq',2,19),('dw',9,76),('stg',9,54)), 'Warehouse inventory mismatch')
        require(scalar(cur,"SELECT COUNT(*) FROM sys.foreign_keys f JOIN sys.tables t ON t.object_id=f.parent_object_id JOIN sys.schemas s ON s.schema_id=t.schema_id WHERE s.name IN ('stg','dw','audit','dq');")==15, 'Foreign key inventory mismatch')
        require(scalar(cur,"SELECT COUNT(*) FROM sys.foreign_keys f JOIN sys.tables t ON t.object_id=f.parent_object_id JOIN sys.schemas s ON s.schema_id=t.schema_id WHERE s.name IN ('stg','dw','audit','dq') AND (f.is_disabled=1 OR f.is_not_trusted=1 OR f.delete_referential_action<>0 OR f.update_referential_action<>0);")==0, 'Untrusted, disabled or cascading FK')
        print('PASS: 22 tables, 168 columns and 15 trusted non-cascading foreign keys.')
        validate_seeds(cur)
        for spec in DIMENSIONS:
            where=' WHERE payment_method_key<>0' if spec.name=='dim_payment_method' else ''
            check_projection(cur,spec.name,spec.source,f'SELECT {cols(spec.columns)} FROM dw.[{spec.name}]{where}',spec.expected)
        print('PASS: Six dimensions, 137328 rows; seed and mapped attributes verified.')
        for spec in FACTS:
            check_projection(cur,spec.name,spec.projection,f'SELECT {cols(spec.columns)} FROM dw.[{spec.name}]',spec.expected)
        for name in ('fact_order_item','fact_payment'):
            require(scalar(cur,f'''SELECT COUNT_BIG(*) FROM dw.[{name}] f LEFT JOIN dw.fact_order o ON o.order_id=f.order_id
                WHERE o.order_id IS NULL OR f.customer_key<>o.customer_key OR f.purchase_date_key<>o.purchase_date_key OR f.order_status_key<>o.order_status_key;''')==0,f'{name}: inconsistent shared keys')
        print('PASS: Three facts, 315977 rows; mapped attributes and cross-fact keys verified.')
    finally:
        cur.close()
    require(len(reconcile_facts(target))==7,'Expected seven baseline comparisons')
    kpis=compare_kpis(source,target)
    require(len(kpis)==34,'Expected 34 executive KPIs')
    require_match(kpis)
    print('PASS: Seven fact baseline metrics and 34/34 executive KPI comparisons.')
    print('PASS: Business-layer inventory = 1023079 rows.')


def validate_evidence(role, run, tasks, issues, recs):
    incremental=role in ('january','restoration','february')
    failed=role in ('duplicate','kpi_failure')
    status='FAILED' if failed else 'SUCCEEDED'
    bounds=(datetime(2018,1,1),datetime(2018,2,1)) if role=='january' else (datetime(2018,2,1),datetime(2018,3,1)) if incremental else (None,None)
    require(run is not None and tuple(run[:4])==('INCREMENTAL' if incremental else 'FULL',*bounds,status),f'{role}: run metadata mismatch')
    require(run[4] is not None and (('ROLLED_BACK' in (run[5] or '')) if failed else run[5] is None),f'{role}: run finalization mismatch')
    stages=STAGES[:2] if role=='duplicate' else STAGES
    expected=tuple((s,'FAILED' if failed and s==stages[-1] else 'SUCCEEDED','ORDER_COHORT' if incremental else 'FULL_SNAPSHOT') for s in stages)
    require(tuple(tuple(t[:3]) for t in tasks)==expected,f'{role}: task history mismatch')
    if incremental:
        require(tasks[2][3]==0 and tasks[3][3]==(21352 if role=='restoration' else 0),f'{role}: fact or dimension loaded count mismatch')
    require(issues=={'WARNING':1128,**({'ERROR':1} if role=='duplicate' else {})},f'{role}: DQ evidence mismatch')
    expected_counts={BATCH_SCOPE:(10,10),GLOBAL_SCOPE:(7,7),SCOPE:(34,34)} if incremental else {STAGING_SCOPE:(12,12)}
    if not incremental and role!='duplicate':
        expected_counts[GLOBAL_SCOPE]=(7,7)
        if role in ('enhanced','kpi_failure'):
            expected_counts[SCOPE]=(34,32 if failed else 34)
    require(recs==expected_counts,f'{role}: reconciliation evidence mismatch: {recs}')


def check_evidence(target, ids):
    require(len(ids)==8 and len(set(ids))==8 and tuple(sorted(ids))==tuple(ids) and min(ids)>0,'Supply eight distinct increasing positive run IDs in evidence-role order')
    cur=target.cursor()
    try:
        for role,run_id in zip(ROLES,ids):
            run=cur.execute('SELECT load_mode,batch_start,batch_end,status,ended_at_utc,error_message FROM audit.etl_run WHERE run_id=?;',run_id).fetchone()
            tasks=cur.execute('SELECT stage_name,status,entity_name,loaded_count FROM audit.etl_task WHERE run_id=? ORDER BY task_id;',run_id).fetchall()
            issues=dict(cur.execute('SELECT severity,COUNT_BIG(*) FROM dq.data_quality_issue WHERE run_id=? GROUP BY severity;',run_id).fetchall())
            recs={r[0]:(r[1],r[2]) for r in cur.execute('SELECT comparison_scope,COUNT_BIG(*),SUM(CONVERT(bigint,is_pass)) FROM dq.reconciliation_result WHERE run_id=? GROUP BY comparison_scope;',run_id).fetchall()}
            validate_evidence(role,run,tasks,issues,recs)
            if role=='duplicate':
                n=cur.execute("SELECT COUNT_BIG(*) FROM dq.data_quality_issue WHERE run_id=? AND rule_id='DQ-DUP-01' AND severity='ERROR' AND disposition='BLOCKED';",run_id).fetchone()[0]
                require(n==1,'Duplicate failure evidence missing')
            if role=='kpi_failure':
                rows={r[0]:tuple(r[1:]) for r in cur.execute('SELECT metric_name,source_value,target_value,variance FROM dq.reconciliation_result WHERE run_id=? AND comparison_scope=? AND is_pass=0;',run_id,SCOPE).fetchall()}
                require(rows=={'on_time_orders':(89936,89935,-1),'shipping_breached_late_rate_pct':(Decimal('20.80'),Decimal('20.81'),Decimal('0.01'))},'KPI failure evidence differs')
            print(f'PASS: Run {run_id} ({role}) — {run[3]}; {sum(n for n,p in recs.values())} comparisons.')
    finally:
        cur.close()
    print('PASS: Eight selected execution histories; six successes and two controlled failures.')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config')
    parser.add_argument('--evidence-runs',nargs=8,type=int,metavar='ID',help='Chronological IDs for: '+', '.join(ROLES))
    args=parser.parse_args()
    settings=load_settings(args.config)
    with database_connection(settings,'source') as source, database_connection(settings,'target') as target:
        check_business(source,target,settings.batch_size)
        if args.evidence_runs:
            check_evidence(target,args.evidence_runs)
        else:
            print('Audit history not requested; business-layer acceptance only.')
    print('PASS: Post-load acceptance complete; no data or audit writes performed.')

if __name__=='__main__':
    main()
