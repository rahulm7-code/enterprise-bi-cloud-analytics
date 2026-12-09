"""Read-only smoke test. Run from repository root: python -m src.check_connections."""
import argparse

from .config import load_settings
from .db import database_connection


def scalar(conn, sql):
    cursor = conn.cursor()
    try:
        return cursor.execute(sql).fetchone()[0]
    finally:
        cursor.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", help="Optional path to the local settings JSON")
    args = parser.parse_args()
    settings = load_settings(args.config)
    with database_connection(settings, "source") as source:
        print("Source database:", scalar(source, "SELECT DB_NAME();"))
        print("Source orders:", scalar(source, "SELECT COUNT_BIG(*) FROM core.orders;"))
        print("Source autocommit:", source.autocommit)
    with database_connection(settings, "target") as target:
        print("Target database:", scalar(target, "SELECT DB_NAME();"))
        schemas = scalar(target, "SELECT COUNT(*) FROM sys.schemas WHERE name IN ('stg','dw','audit','dq');")
        tables = scalar(target, "SELECT COUNT(*) FROM sys.tables AS t JOIN sys.schemas AS s ON t.schema_id=s.schema_id WHERE s.name IN ('stg','dw','audit','dq');")
        print("Target required schemas:", schemas)
        print("Target warehouse tables:", tables)
        print("Target calendar rows:", scalar(target, "SELECT COUNT_BIG(*) FROM dw.dim_date;"))
        print("Target order fact rows:", scalar(target, "SELECT COUNT_BIG(*) FROM dw.fact_order;"))
        print("Target autocommit:", target.autocommit)
        options = scalar(target, """SELECT CASE WHEN SESSIONPROPERTY('QUOTED_IDENTIFIER')=1
            AND SESSIONPROPERTY('ANSI_NULLS')=1 AND SESSIONPROPERTY('ANSI_PADDING')=1
            AND SESSIONPROPERTY('ANSI_WARNINGS')=1 AND SESSIONPROPERTY('ARITHABORT')=1
            AND SESSIONPROPERTY('CONCAT_NULL_YIELDS_NULL')=1
            AND SESSIONPROPERTY('NUMERIC_ROUNDABORT')=0 THEN 1 ELSE 0 END;""")
        print("Required target session options:", options)
        if schemas != 4 or tables != 22 or options != 1:
            raise RuntimeError("Target structure or session configuration does not match the current contract.")
    print("PASS: Source and target connectivity, database context and session settings.")


if __name__ == "__main__":
    main()
