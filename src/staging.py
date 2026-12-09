"""Full snapshot staging refresh. Only the nine allowlisted target tables are written."""
from dataclasses import dataclass
from time import perf_counter

from .config import SOURCE_DATABASE, TARGET_DATABASE
from .extract import count_rows, extract_batches
from .source_contract import TABLES


@dataclass(frozen=True)
class TableResult:
    table: str
    source_rows: int
    extracted_rows: int
    staged_rows: int
    batches: int


@dataclass(frozen=True)
class LoadResult:
    tables: tuple[TableResult, ...]
    financial_totals: dict
    elapsed_seconds: float


def insert_sql(table: str) -> str:
    if table not in TABLES:
        raise ValueError(f"Unsupported staging table: {table!r}")
    columns = TABLES[table].columns
    names = ", ".join(f"[{c}]" for c in columns)
    placeholders = ", ".join("?" for _ in columns)
    return f"INSERT INTO [stg].[{table}] ({names}) VALUES ({placeholders});"


def _scalar(connection, sql):
    cursor = connection.cursor()
    try:
        return cursor.execute(sql).fetchone()[0]
    finally:
        cursor.close()


def _financial_totals(connection, schema):
    if schema not in ("core", "stg"):
        raise ValueError("Unsupported schema.")
    # SQL SUM over DECIMAL retains exact decimal arithmetic; NULL is not zero.
    cursor = connection.cursor()
    try:
        item = cursor.execute(
            f"SELECT SUM(price), SUM(freight_value) FROM [{schema}].[order_items];"
        ).fetchone()
        payment = cursor.execute(
            f"SELECT SUM(payment_value) FROM [{schema}].[order_payments];"
        ).fetchone()[0]
        return {"item_price": item[0], "item_freight": item[1], "payment_value": payment}
    finally:
        cursor.close()


def refresh_staging(source, target, batch_size: int, *, commit: bool = True) -> LoadResult:
    """Refresh staging; by default own the target transaction.

    With commit=False, the caller owns commit and rollback, including failures.

    Assumes a fixed source snapshot and no concurrent staging writers. On any
    pre-commit failure, roll back every target change. A connection loss at
    commit can leave the outcome uncertain; inspect and replay before proceeding.
    Does not create audit rows or publish facts. Safe replay replaces staging only.
    """
    if type(commit) is not bool:
        raise ValueError("commit must be a boolean.")
    if type(batch_size) is not int or not 1 <= batch_size <= 100000:
        raise ValueError("batch_size must be an integer between 1 and 100000.")
    if source is target or source.autocommit is not True or target.autocommit is not False:
        raise ValueError("Separate source autocommit and target transactional connections required.")
    if _scalar(source, "SELECT DB_NAME();") != SOURCE_DATABASE:
        raise RuntimeError("Incorrect source database context.")
    if _scalar(target, "SELECT DB_NAME();") != TARGET_DATABASE:
        raise RuntimeError("Incorrect target database context.")
    started = perf_counter()
    results = []
    try:
        # Fail early if the fixed baseline changed, before any staging writes.
        counts = {name: count_rows(source, name) for name in TABLES}
        for name, spec in TABLES.items():
            if counts[name] != spec.baseline_rows:
                raise RuntimeError(f"Source baseline mismatch for {name}: {counts[name]} != {spec.baseline_rows}")
        source_totals = _financial_totals(source, "core")
        cursor = target.cursor()
        try:
            for name in TABLES:
                cursor.execute(f"DELETE FROM [stg].[{name}];")
                extracted = batches = 0
                with extract_batches(source, name, batch_size) as stream:
                    for rows in stream:
                        # Standard executemany supports native Decimal, datetime,
                        # Unicode and nullable NVARCHAR(MAX) without array binding.
                        cursor.executemany(insert_sql(name), rows)
                        extracted += len(rows)
                        batches += 1
                staged = int(cursor.execute(f"SELECT COUNT_BIG(*) FROM [stg].[{name}];").fetchone()[0])
                if counts[name] != extracted or extracted != staged:
                    raise RuntimeError(f"Count mismatch for {name}: source={counts[name]}, extracted={extracted}, staged={staged}")
                results.append(TableResult(name, counts[name], extracted, staged, batches))
        finally:
            cursor.close()
        target_totals = _financial_totals(target, "stg")
        if source_totals != target_totals:
            raise RuntimeError("Source-to-staging financial totals differ.")
        if any(count_rows(source, name) != n for name, n in counts.items()):
            raise RuntimeError("Source counts changed during extraction.")
        if _financial_totals(source, "core") != source_totals:
            raise RuntimeError("Source financial totals changed during extraction.")
        if commit:
            target.commit()
    except BaseException:
        if commit:
            try:
                target.rollback()
            except Exception as rollback_error:
                # Preserve the original failure and report inability to verify rollback.
                import warnings
                warnings.warn(f"Rollback failed; inspect target before retry: {rollback_error}", RuntimeWarning)
        raise
    return LoadResult(tuple(results), source_totals, perf_counter() - started)
