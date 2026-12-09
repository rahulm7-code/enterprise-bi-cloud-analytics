"""Read source tables in bounded batches without altering native SQL values."""
from contextlib import contextmanager

from .source_contract import TABLES


def select_sql(table: str) -> str:
    """Identifiers come exclusively from the fixed, reviewed table contract."""
    spec = TABLES[table]
    columns = ", ".join(f"[{column}]" for column in spec.columns)
    return f"SELECT {columns} FROM [core].[{table}];"


def count_rows(source, table: str) -> int:
    if table not in TABLES:
        raise ValueError(f"Unsupported source table: {table!r}")
    cursor = source.cursor()
    try:
        return int(cursor.execute(f"SELECT COUNT_BIG(*) FROM [core].[{table}];").fetchone()[0])
    finally:
        cursor.close()


@contextmanager
def extract_batches(source, table: str, batch_size: int):
    """Yield an iterator within a cursor scope; caller supplies guarded source connection.

    Rows retain pyodbc's native values (including Decimal, datetime and None).
    The cursor closes even if the consumer stops early or raises an exception.
    No ordering is promised; full-snapshot processing does not depend on row order.
    """
    if type(batch_size) is not int or not 1 <= batch_size <= 100000:
        raise ValueError("batch_size must be an integer between 1 and 100000.")
    if table not in TABLES:
        raise ValueError(f"Unsupported source table: {table!r}")
    cursor = source.cursor()
    try:
        cursor.execute(select_sql(table))
        actual = tuple(column[0] for column in cursor.description)
        if actual != TABLES[table].columns:
            raise RuntimeError(f"Unexpected result columns for {table}: {actual!r}")

        def batches():
            while True:
                rows = cursor.fetchmany(batch_size)
                if not rows:
                    break
                yield [tuple(row) for row in rows]

        yield batches()
    finally:
        cursor.close()
