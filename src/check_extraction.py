"""Consume all nine source tables and compare observed counts to the fixed baseline."""
import argparse
from time import perf_counter

from .config import load_settings
from .db import database_connection
from .extract import count_rows, extract_batches
from .source_contract import TABLES


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", help="Optional settings JSON path")
    args = parser.parse_args()
    settings = load_settings(args.config)
    total_rows = total_batches = 0
    failures = []
    started = perf_counter()
    print(f"Batch size: {settings.batch_size}")
    with database_connection(settings, "source") as source:
        for table, spec in TABLES.items():
            source_count = count_rows(source, table)
            extracted = batches = 0
            with extract_batches(source, table, settings.batch_size) as stream:
                for batch in stream:
                    extracted += len(batch)
                    batches += 1
            passed = spec.baseline_rows == source_count == extracted
            print(f"{table}: expected={spec.baseline_rows} source={source_count} "
                  f"extracted={extracted} batches={batches} {'PASS' if passed else 'FAIL'}")
            if not passed:
                failures.append(table)
            total_rows += extracted
            total_batches += batches
    print(f"Tables: {len(TABLES)}")
    print(f"Columns: {sum(len(spec.columns) for spec in TABLES.values())}")
    print(f"Total extracted rows: {total_rows}")
    print(f"Total batches: {total_batches}")
    print(f"Elapsed seconds: {perf_counter() - started:.2f}")
    if failures:
        raise SystemExit("FAIL: Count mismatch for " + ", ".join(failures))
    print("PASS: All nine source tables extracted and reconciled to the fixed baseline.")


if __name__ == "__main__":
    main()
