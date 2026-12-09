"""Evaluate the full staging snapshot; optionally inject rollback-only test cases."""
import argparse
from collections import Counter
from .config import load_settings
from .db import database_connection
from .quality import RULES, evaluate_quality, verify_full_snapshot, require_target
from .staging import _financial_totals


def run_self_test(connection, baseline, batch_size):
    """Dedicated target connection, no concurrent writers; never commit test data."""
    if connection.autocommit:
        raise RuntimeError('Self-test requires explicit transactions.')
    require_target(connection)
    original_totals = _financial_totals(connection, "stg")
    cursor = connection.cursor()
    try:
        # Duplicate an existing customer using the actual source columns.
        cursor.execute('''INSERT INTO stg.customers
            (customer_id, customer_unique_id, customer_zip_code_prefix, customer_city, customer_state)
            SELECT TOP (1) customer_id, customer_unique_id, customer_zip_code_prefix, customer_city, customer_state
            FROM stg.customers ORDER BY customer_id;''')
        # Select one positive payment; make it anomalous without changing its key.
        cursor.execute('''UPDATE TOP (1) stg.order_payments
            SET payment_value = -1 WHERE payment_value > 0;''')
        injected = evaluate_quality(connection, batch_size)
        if injected.counts['DQ-DUP-01'] != baseline.counts['DQ-DUP-01'] + 1:
            raise RuntimeError('Duplicate injection was not detected.')
        if injected.counts['DQ-PAY-01'] != baseline.counts['DQ-PAY-01'] + 1:
            raise RuntimeError('Payment anomaly injection was not detected.')
    finally:
        try:
            cursor.close()
        finally:
            connection.rollback()
    verify_full_snapshot(connection)
    if _financial_totals(connection, "stg") != original_totals:
        raise RuntimeError("Financial totals differ after rollback.")
    restored = evaluate_quality(connection, batch_size)
    if restored.counts != baseline.counts or Counter(restored.findings) != Counter(baseline.findings):
        raise RuntimeError('DQ findings differ after rollback.')
    print('PASS: Duplicate key injection detected as blocking.')
    print('PASS: Negative payment injection detected as warning.')
    print('PASS: Rollback restored staging counts, financial totals and DQ findings.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', help='Optional settings JSON path')
    parser.add_argument('--self-test', action='store_true', help='Run rollback-only synthetic tests')
    args = parser.parse_args()
    settings = load_settings(args.config)
    with database_connection(settings, 'target') as connection:
        verify_full_snapshot(connection)
        result = evaluate_quality(connection, settings.batch_size)
        print('PASS: Full staging count baseline verified.')
        for rule in RULES:
            print(f'{rule.rule_id} {rule.severity} {rule.entity}: {result.counts[rule.rule_id]} | {rule.detail}')
        print(f'Rules evaluated: {len(RULES)}')
        print(f'Blocking findings: {result.blocking}')
        print(f'Warning findings: {result.warnings}')
        print('Counts are rule hits, not distinct affected records.')
        if result.blocking:
            raise SystemExit('FAIL: Blocking DQ violations; do not publish dimensions or facts.')
        print('PASS: No blocking staging quality findings.')
        if args.self_test:
            run_self_test(connection, result, settings.batch_size)
        print('No DQ audit records persisted; audit integration follows in Step 4.7.')


if __name__ == '__main__':
    main()
