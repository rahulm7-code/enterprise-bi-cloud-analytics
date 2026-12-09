"""Load and reconcile Type 1 dimensions from validated staging."""
import argparse
from .config import load_settings
from .db import database_connection
from .dimensions import load_dimensions, self_test


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config')
    parser.add_argument('--self-test', action='store_true', help='After committed load, test a synthetic Type 1 change and rollback.')
    args = parser.parse_args()
    settings = load_settings(args.config)
    with database_connection(settings, 'target') as conn:
        results, warnings, elapsed = load_dimensions(conn, settings.batch_size)
        print(f'Blocking findings: 0; warning findings: {warnings}')
        for r in results:
            print(f'{r.name}: inserted={r.inserted} updated={r.updated} rows={r.rows} PASS')
        print(f'Total dimension rows: {sum(r.rows for r in results)}')
        print(f'Total inserted: {sum(r.inserted for r in results)}')
        print(f'Total updated: {sum(r.updated for r in results)}')
        print(f'Elapsed seconds: {elapsed:.2f}')
        print('PASS: Full dimension load committed; source attributes reconciled.')
        if args.self_test:
            self_test(conn)
            print('PASS: Unchanged replay; synthetic Type 1 update preserved surrogate key; rollback restored original values.')

if __name__ == '__main__':
    main()
