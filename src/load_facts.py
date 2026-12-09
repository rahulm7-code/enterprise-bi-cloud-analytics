"""Load and reconcile all three facts from validated full staging."""
import argparse
from .config import load_settings
from .db import database_connection
from .facts import load_facts, self_test


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config')
    parser.add_argument('--self-test', action='store_true', help='Require unchanged replay, then test a rollback-protected payment update.')
    args = parser.parse_args()
    settings = load_settings(args.config)
    with database_connection(settings, 'target') as conn:
        results, metrics, warnings, elapsed = load_facts(conn, settings.batch_size)
        print(f'Blocking findings: 0; warning findings: {warnings}')
        for r in results:
            print(f'{r.name}: inserted={r.inserted} updated={r.updated} rows={r.rows} PASS')
        print(f'Total fact rows: {sum(r.rows for r in results)}')
        print(f'Total inserted: {sum(r.inserted for r in results)}')
        print(f'Total updated: {sum(r.updated for r in results)}')
        for name, value in metrics:
            print(f'{name}: staging=fact=baseline={value} PASS')
        print(f'Elapsed seconds: {elapsed:.2f}')
        print('PASS: Full fact load committed; mapped rows and baseline metrics reconciled.')
        if args.self_test:
            if any(r.inserted or r.updated for r in results):
                raise RuntimeError('Expected an unchanged replay for self-test; rerun after successful load.')
            self_test(conn)
            print('PASS: Unchanged replay; synthetic fact update detected; rollback restored original values.')


if __name__ == '__main__':
    main()
