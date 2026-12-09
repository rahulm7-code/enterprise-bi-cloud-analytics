"""Set-based Type 1 dimension maintenance; fixed full historical snapshot."""
from dataclasses import dataclass
from time import perf_counter
from .quality import require_target, verify_full_snapshot, evaluate_quality

@dataclass(frozen=True)
class Dimension:
    name: str
    key: str
    natural: str
    attributes: tuple[str, ...]
    source: str
    expected: int

    @property
    def columns(self):
        return (self.natural, *self.attributes)


def geo(name, key, prefix, expected):
    attrs = (("customer_unique_id",) if name == "customer" else ()) + (
        f"{name}_zip_code_prefix", f"{name}_city", f"{name}_state",
        "representative_latitude", "representative_longitude")
    cols = ", ".join(f"s.[{c}]" if not c.startswith("representative_") else f"g.[{c}]" for c in (key, *attrs))
    return Dimension(f"dim_{name}", f"{name}_key", key, attrs,
        f"SELECT {cols} FROM stg.[{prefix}] s LEFT JOIN stg.geolocation_zip g ON g.geolocation_zip_code_prefix=s.[{name}_zip_code_prefix]", expected)

PRODUCT_ATTRS = ("product_category_name", "product_category_name_english", "product_name_length",
    "product_description_length", "product_photos_qty", "product_weight_g", "product_length_cm",
    "product_height_cm", "product_width_cm")
DIMENSIONS = (
    geo("customer", "customer_id", "customers", 99441),
    Dimension("dim_product", "product_key", "product_id", PRODUCT_ATTRS,
        "SELECT p.product_id, p.product_category_name, t.product_category_name_english, " +
        ", ".join(f"p.[{c}]" for c in PRODUCT_ATTRS[2:]) +
        " FROM stg.products p LEFT JOIN stg.product_category_translation t ON t.product_category_name=p.product_category_name", 32951),
    geo("seller", "seller_id", "sellers", 3095),
    Dimension("dim_order_status", "order_status_key", "order_status", (),
        "SELECT DISTINCT order_status FROM stg.orders", 8),
    Dimension("dim_payment_method", "payment_method_key", "payment_type", ("payment_method_label",),
        "SELECT DISTINCT LOWER(LTRIM(RTRIM(payment_type))) AS payment_type, "
        "CASE LOWER(LTRIM(RTRIM(payment_type))) WHEN 'boleto' THEN 'Boleto' "
        "WHEN 'credit_card' THEN 'Credit card' WHEN 'debit_card' THEN 'Debit card' "
        "WHEN 'not_defined' THEN 'Not defined' WHEN 'voucher' THEN 'Voucher' "
        "ELSE LOWER(LTRIM(RTRIM(payment_type))) END AS payment_method_label "
        "FROM stg.order_payments WHERE NULLIF(LTRIM(RTRIM(payment_type)), '') IS NOT NULL", 5),
)

@dataclass(frozen=True)
class DimensionResult:
    name: str
    inserted: int
    updated: int
    rows: int


def _columns(columns, alias):
    return ', '.join(f'{alias}.[{c}]' for c in columns)


def statements(spec):
    """Only fixed registry identifiers are used; EXCEPT handles NULL comparisons."""
    if spec not in DIMENSIONS:
        raise ValueError('Unknown dimension specification.')
    table = f'dw.[{spec.name}]'
    match = f'd.[{spec.natural}]=s.[{spec.natural}]'
    update = None
    if spec.attributes:
        assignments = ', '.join(f'[{c}]=s.[{c}]' for c in spec.attributes)
        # Compare native values; byte comparison for text attributes also detects case/trailing spaces.
        text_columns = {'customer_unique_id','customer_city','customer_state','seller_city','seller_state',
                        'product_category_name','product_category_name_english','payment_method_label'}
        def comparison(alias):
            return ', '.join(f'CONVERT(varbinary(8000), {alias}.[{c}])' if c in text_columns else f'{alias}.[{c}]' for c in spec.attributes)
        update = (f'UPDATE d SET {assignments} FROM {table} d JOIN ({spec.source}) s ON {match} '
                  f'WHERE EXISTS (SELECT {comparison("d")} EXCEPT SELECT {comparison("s")});')
    insert = (f'INSERT INTO {table} ({", ".join(f"[{c}]" for c in spec.columns)}) '
              f'SELECT {_columns(spec.columns,"s")} FROM ({spec.source}) s '
              f'WHERE NOT EXISTS (SELECT 1 FROM {table} d WHERE {match});')
    return update, insert


def scalar(cursor, sql):
    return cursor.execute(sql).fetchone()[0]


def affected(cursor, sql):
    # NOCOUNT is ON on our connections: explicitly return @@ROWCOUNT in same batch.
    return scalar(cursor, sql + '\nSELECT CONVERT(bigint, @@ROWCOUNT);')


def validate_seeds(cursor):
    count = scalar(cursor, "SELECT COUNT_BIG(*) FROM dw.dim_date WHERE calendar_date BETWEEN '20160101' AND '20201231';")
    total = scalar(cursor, 'SELECT COUNT_BIG(*) FROM dw.dim_date;')
    if count != 1827 or total != 1827:
        raise RuntimeError('Calendar baseline mismatch.')
    if scalar(cursor, "SELECT COUNT_BIG(*) FROM dw.dim_payment_method WHERE payment_method_key=0 AND payment_type IS NULL AND payment_method_label='Unknown';") != 1:
        raise RuntimeError('Unknown payment member missing or invalid.')


def apply_dimensions(connection):
    """Apply and reconcile dimensions within caller's transaction; never commit."""
    if connection.autocommit:
        raise RuntimeError('Explicit target transaction required.')
    require_target(connection)
    cursor = connection.cursor()
    try:
        validate_seeds(cursor)
        results = [DimensionResult('dim_date', 0, 0, 1827)]
        for spec in DIMENSIONS:
            update, insert = statements(spec)
            updated = affected(cursor, update) if update else 0
            inserted = affected(cursor, insert)
            table = f'dw.[{spec.name}]'
            where = ' WHERE payment_method_key<>0' if spec.name == 'dim_payment_method' else ''
            actual = scalar(cursor, f'SELECT COUNT_BIG(*) FROM {table}{where};')
            cols = ', '.join(f'[{c}]' for c in spec.columns)
            target = f'SELECT {cols} FROM {table}{where}'
            missing = scalar(cursor, f'SELECT COUNT_BIG(*) FROM ({spec.source} EXCEPT {target}) q;')
            extra = scalar(cursor, f'SELECT COUNT_BIG(*) FROM ({target} EXCEPT {spec.source}) q;')
            if actual != spec.expected or missing or extra:
                raise RuntimeError(f'Dimension reconciliation failed: {spec.name}, rows={actual}, missing={missing}, extra={extra}.')
            results.append(DimensionResult(spec.name, inserted, updated, actual + bool(where)))
        return tuple(results)
    finally:
        cursor.close()


def load_dimensions(connection, batch_size=2000):
    """Standalone full load. Reusable apply_dimensions leaves transaction ownership to caller."""
    if connection.autocommit:
        raise RuntimeError('Explicit target transaction required.')
    start = perf_counter()
    try:
        verify_full_snapshot(connection)
        quality = evaluate_quality(connection, batch_size)
        if quality.blocking:
            raise RuntimeError(f'Blocking staging findings: {quality.blocking}.')
        results = apply_dimensions(connection)
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    return results, quality.warnings, perf_counter()-start


def self_test(connection):
    """Simulate a product attribute update in staging, then roll back both layers."""
    if connection.autocommit:
        raise RuntimeError('Explicit target transaction required.')
    require_target(connection)
    cursor = connection.cursor()
    try:
        original = cursor.execute('SELECT TOP (1) product_id, product_key, product_name_length FROM dw.dim_product ORDER BY product_key;').fetchone()
        if original is None:
            raise RuntimeError('Load dimensions before running self-test.')
        pid, key, old = original
        if any((r.inserted or r.updated) for r in apply_dimensions(connection)):
            raise RuntimeError('Expected an unchanged replay before synthetic test.')
        new = 1 if old is None or old != 1 else 2
        cursor.execute('UPDATE stg.products SET product_name_length=? WHERE product_id=?;', new, pid)
        results = apply_dimensions(connection)
        expected = [r for r in results if r.name == 'dim_product'][0]
        actual = cursor.execute('SELECT product_key, product_name_length FROM dw.dim_product WHERE product_id=?;', pid).fetchone()
        if tuple(actual) != (key, new) or expected.updated != 1 or any(r.inserted for r in results) or sum(r.updated for r in results) != 1:
            raise RuntimeError('Type 1 synthetic update failed.')
    finally:
        cursor.close()
        connection.rollback()
    cursor = connection.cursor()
    try:
        actual = cursor.execute('SELECT product_key, product_name_length FROM dw.dim_product WHERE product_id=?;', pid).fetchone()
        stage = cursor.execute('SELECT product_name_length FROM stg.products WHERE product_id=?;', pid).fetchone()
        if tuple(actual) != (key, old) or stage[0] != old:
            raise RuntimeError('Synthetic update rollback verification failed.')
    finally:
        cursor.close()
        connection.rollback()
