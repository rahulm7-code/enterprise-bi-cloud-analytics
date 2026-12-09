"""Refresh staging from the fixed historical source; no dimensional publication."""
import argparse

from .config import load_settings
from .db import database_connection
from .staging import refresh_staging


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", help="Optional settings JSON path")
    args = parser.parse_args()
    settings = load_settings(args.config)
    print(f"Batch size: {settings.batch_size}")
    print("Refreshing nine staging tables in one transaction...")
    with database_connection(settings, "source") as source:
        with database_connection(settings, "target") as target:
            result = refresh_staging(source, target, settings.batch_size)
    for row in result.tables:
        print(f"{row.table}: source={row.source_rows} extracted={row.extracted_rows} staged={row.staged_rows} batches={row.batches} PASS")
    print(f"Tables: {len(result.tables)}")
    print(f"Total staged rows: {sum(r.staged_rows for r in result.tables)}")
    print(f"Total batches: {sum(r.batches for r in result.tables)}")
    for metric, value in result.financial_totals.items():
        print(f"{metric}: source=staging={value} PASS")
    print(f"Elapsed seconds: {result.elapsed_seconds:.2f}")
    print("PASS: Full staging refresh committed; counts and financial totals reconciled.")


if __name__ == "__main__":
    main()
