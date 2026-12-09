"""Read-only standalone comparison of the original executive KPIs."""
import argparse
from .config import load_settings
from .db import database_connection
from .reconciliation import compare_kpis, require_match


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config')
    args=parser.parse_args()
    settings=load_settings(args.config)
    with database_connection(settings,'source') as source, database_connection(settings,'target') as target:
        results=compare_kpis(source,target)
        for name,left,right in results:
            print(f'{name}: source={left} warehouse={right} variance={right-left} {"PASS" if left==right else "FAIL"}')
        print(f'Executive KPI comparisons: {sum(a==b for _,a,b in results)}/{len(results)}')
        require_match(results)
        print('PASS: Original executive KPI summary reconciled at report precision.')

if __name__=='__main__':
    main()
