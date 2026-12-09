"""Execute bounded historical replay against a populated fixed warehouse."""
import argparse
from datetime import date
from .config import load_settings
from .db import database_connection
from .incremental import Window, run_incremental, BATCH_SCOPE, GLOBAL_SCOPE
from .reconciliation import SCOPE, KPI_COUNT
from .pipeline import STAGES


def verify_audit(settings, result):
    with database_connection(settings,'target') as conn:
        cur=conn.cursor()
        try:
            run=cur.execute('SELECT load_mode,batch_start,batch_end,status,ended_at_utc,error_message FROM audit.etl_run WHERE run_id=?;',result.run_id).fetchone()
            tasks=tuple(tuple(r) for r in cur.execute('SELECT stage_name,status,entity_name FROM audit.etl_task WHERE run_id=? ORDER BY task_id;',result.run_id).fetchall())
            counts={r[0]:(r[1],r[2]) for r in cur.execute('SELECT comparison_scope,COUNT_BIG(*),SUM(CONVERT(bigint,is_pass)) FROM dq.reconciliation_result WHERE run_id=? GROUP BY comparison_scope;',result.run_id).fetchall()}
            issues=dict(cur.execute('SELECT severity,COUNT_BIG(*) FROM dq.data_quality_issue WHERE run_id=? GROUP BY severity;',result.run_id).fetchall())
            if (not run or tuple(run[:4])!=('INCREMENTAL',*result.window.params,'SUCCEEDED') or run[4] is None or run[5] is not None
                or tasks!=tuple((s,'SUCCEEDED','ORDER_COHORT') for s in STAGES)
                or counts!={BATCH_SCOPE:(10,10),GLOBAL_SCOPE:(7,7),SCOPE:(KPI_COUNT,KPI_COUNT)}
                or issues.get('ERROR',0) or issues.get('WARNING',0)!=result.warnings):
                raise RuntimeError(f'Committed run {result.run_id}: audit verification failed; inspect before retry.')
        finally:
            cur.close()
    print(f'Run {result.run_id}: INCREMENTAL SUCCEEDED; tasks=5; warnings={result.warnings}; passed reconciliations={result.comparisons}/{result.comparisons}')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--start',required=True,type=date.fromisoformat)
    parser.add_argument('--end',required=True,type=date.fromisoformat,help='Exclusive end date')
    parser.add_argument('--config')
    parser.add_argument('--simulate-missing',action='store_true',help='Remove and restore only cohort facts inside one transaction; requires full baseline.')
    args=parser.parse_args()
    window=Window(args.start,args.end)
    settings=load_settings(args.config)
    with database_connection(settings,'source') as source, database_connection(settings,'target') as target, database_connection(settings,'target') as audit:
        result=run_incremental(source,target,audit,window,settings.batch_size,simulate_missing=args.simulate_missing)
    print(f'Run ID: {result.run_id}; window=[{window.start}, {window.end})')
    for name,expected,actual in result.staging:
        print(f'{name}: source={expected} staged={actual} PASS')
    for fact in result.facts:
        print(f'{fact.name}: inserted={fact.inserted} updated={fact.updated} cohort_rows={fact.rows} PASS')
    if result.removed:
        print(f'Simulated missing facts restored: {sum(n for _,n in result.removed)}')
    print(f'Total fact inserts: {sum(f.inserted for f in result.facts)}; updates: {sum(f.updated for f in result.facts)}')
    print(f'Elapsed seconds: {result.elapsed_seconds:.2f}')
    verify_audit(settings,result)
    print('PASS: Cohort replay committed; full fact baseline and executive KPIs reconciled.')


if __name__=='__main__':
    main()
