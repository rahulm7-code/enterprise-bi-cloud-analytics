"""Full-snapshot fact maintenance; caller-owned transaction for future orchestration."""
from dataclasses import dataclass
from decimal import Decimal
from time import perf_counter
from .quality import require_target, verify_full_snapshot, evaluate_quality
from .dimensions import affected, scalar, validate_seeds
from .source_contract import TABLES

SHARED = ('order_id', 'customer_key', 'purchase_date_key', 'order_status_key')
SHARED_SQL = 'o.order_id, c.customer_key, d.date_key AS purchase_date_key, s.order_status_key'
ORDER_JOIN = '''FROM stg.orders o
JOIN dw.dim_customer c ON c.customer_id=o.customer_id
JOIN dw.dim_date d ON d.calendar_date=CAST(o.order_purchase_timestamp AS date)
JOIN dw.dim_order_status s ON s.order_status=o.order_status'''
ELIGIBLE = "o.order_status='delivered' AND o.order_delivered_customer_date IS NOT NULL AND o.order_estimated_delivery_date IS NOT NULL"
DAYS = 'DATEDIFF(DAY, o.order_purchase_timestamp, o.order_delivered_customer_date)'
DELTA = 'DATEDIFF(DAY, o.order_estimated_delivery_date, o.order_delivered_customer_date)'
BREACH = f'''CASE WHEN {ELIGIBLE} AND o.order_delivered_carrier_date IS NOT NULL
THEN CASE WHEN o.order_delivered_carrier_date>i.shipping_limit_date THEN 1 ELSE 0 END END'''

@dataclass(frozen=True)
class Fact:
    name: str
    source_table: str
    keys: tuple[str, ...]
    columns: tuple[str, ...]
    projection: str

    @property
    def expected(self):
        return TABLES[self.source_table].baseline_rows

    @property
    def temp(self):
        return '#expected_' + self.name

ORDER_COLUMNS = SHARED + ('order_purchase_timestamp','order_approved_at','order_delivered_carrier_date',
    'order_delivered_customer_date','order_estimated_delivery_date','delivery_days','days_vs_estimate',
    'on_time_flag','delivery_segment','latest_review_id','latest_review_score','latest_review_creation_date',
    'latest_review_answer_timestamp','any_shipping_limit_breach')
ITEM_COLUMNS = SHARED + ('order_item_id','product_key','seller_key','shipping_limit_date','price','freight_value','shipping_limit_breach_flag')
PAYMENT_COLUMNS = SHARED + ('payment_sequential','payment_method_key','payment_installments','payment_value')
FACTS = (
    Fact('fact_order','orders',('order_id',),ORDER_COLUMNS,f'''SELECT {SHARED_SQL},
    o.order_purchase_timestamp, o.order_approved_at, o.order_delivered_carrier_date,
    o.order_delivered_customer_date, o.order_estimated_delivery_date,
    CASE WHEN {ELIGIBLE} THEN {DAYS} END AS delivery_days,
    CASE WHEN {ELIGIBLE} THEN {DELTA} END AS days_vs_estimate,
    CAST(CASE WHEN {ELIGIBLE} THEN CASE WHEN {DELTA}<=0 THEN 1 ELSE 0 END END AS bit) AS on_time_flag,
    CAST(CASE WHEN {ELIGIBLE} THEN CASE WHEN {DELTA}<0 THEN 'Early'
        WHEN {DELTA}=0 THEN 'On Time' WHEN {DELTA}<=3 THEN '1-3 Days Late'
        WHEN {DELTA}<=7 THEN '4-7 Days Late' ELSE '8+ Days Late' END END AS varchar(20)) AS delivery_segment,
    r.review_id AS latest_review_id, CAST(r.review_score AS tinyint) AS latest_review_score,
    r.review_creation_date AS latest_review_creation_date, r.review_answer_timestamp AS latest_review_answer_timestamp,
    CAST(b.any_breach AS bit) AS any_shipping_limit_breach
    {ORDER_JOIN}
    LEFT JOIN (SELECT review_id, order_id, review_score, review_creation_date, review_answer_timestamp,
        ROW_NUMBER() OVER(PARTITION BY order_id ORDER BY review_answer_timestamp DESC, review_creation_date DESC, review_row_id DESC) AS rn
        FROM stg.order_reviews) r ON r.order_id=o.order_id AND r.rn=1
    LEFT JOIN (SELECT i.order_id, MAX({BREACH}) AS any_breach
        FROM stg.order_items i JOIN stg.orders o ON o.order_id=i.order_id GROUP BY i.order_id) b ON b.order_id=o.order_id'''),
    Fact('fact_order_item','order_items',('order_id','order_item_id'),ITEM_COLUMNS,f'''SELECT {SHARED_SQL},
    i.order_item_id, p.product_key, v.seller_key, i.shipping_limit_date, i.price, i.freight_value,
    CAST({BREACH} AS bit) AS shipping_limit_breach_flag
    {ORDER_JOIN}
    JOIN stg.order_items i ON i.order_id=o.order_id
    JOIN dw.dim_product p ON p.product_id=i.product_id
    JOIN dw.dim_seller v ON v.seller_id=i.seller_id'''),
    Fact('fact_payment','order_payments',('order_id','payment_sequential'),PAYMENT_COLUMNS,f'''SELECT {SHARED_SQL},
    p.payment_sequential, CASE WHEN NULLIF(LTRIM(RTRIM(p.payment_type)), '') IS NULL THEN 0 ELSE m.payment_method_key END AS payment_method_key,
    p.payment_installments, p.payment_value
    {ORDER_JOIN}
    JOIN stg.order_payments p ON p.order_id=o.order_id
    LEFT JOIN dw.dim_payment_method m ON m.payment_type=LOWER(LTRIM(RTRIM(p.payment_type)))'''),
)

@dataclass(frozen=True)
class FactResult:
    name: str
    inserted: int
    updated: int
    rows: int


def cols(columns, alias=''):
    return ', '.join(f'{alias+"." if alias else ""}[{c}]' for c in columns)


def statements(spec):
    if spec not in FACTS:
        raise ValueError('Unknown fact specification.')
    table = f'dw.[{spec.name}]'
    match = ' AND '.join(f't.[{k}]=s.[{k}]' for k in spec.keys)
    attrs = tuple(c for c in spec.columns if c not in spec.keys)
    assignments = ', '.join(f'[{c}]=s.[{c}]' for c in attrs)
    update = (f'UPDATE t SET {assignments} FROM {table} t JOIN {spec.temp} s ON {match} '
              f'WHERE EXISTS (SELECT {cols(attrs,"t")} EXCEPT SELECT {cols(attrs,"s")});')
    insert = (f'INSERT INTO {table} ({cols(spec.columns)}) SELECT {cols(spec.columns,"s")} '
              f'FROM {spec.temp} s WHERE NOT EXISTS (SELECT 1 FROM {table} t WHERE {match});')
    return update, insert


def apply_facts(connection):
    """Maintain all three facts. Does not commit or delete; fixed full snapshot only."""
    if connection.autocommit:
        raise RuntimeError('Explicit target transaction required.')
    require_target(connection)
    cursor = connection.cursor()
    try:
        validate_seeds(cursor)
        results = []
        for spec in FACTS:
            table = f'dw.[{spec.name}]'
            cursor.execute(f'SELECT {cols(spec.columns,"q")} INTO {spec.temp} FROM ({spec.projection}) q;')
            if scalar(cursor, f'SELECT COUNT_BIG(*) FROM {spec.temp};') != spec.expected:
                raise RuntimeError(f'{spec.name}: projected row count mismatch; check dimension links.')
            if spec.name == 'fact_payment' and scalar(cursor, f'SELECT COUNT_BIG(*) FROM {spec.temp} WHERE payment_method_key IS NULL;'):
                raise RuntimeError('Unresolved nonblank payment method.')
            cursor.execute(f'CREATE UNIQUE CLUSTERED INDEX IX_expected_key ON {spec.temp} ({cols(spec.keys)});')
            update, insert = statements(spec)
            updated, inserted = affected(cursor, update), affected(cursor, insert)
            target = f'SELECT {cols(spec.columns)} FROM {table}'
            expected = f'SELECT {cols(spec.columns)} FROM {spec.temp}'
            actual = scalar(cursor, f'SELECT COUNT_BIG(*) FROM {table};')
            if (actual != spec.expected or
                scalar(cursor, f'SELECT COUNT_BIG(*) FROM ({expected} EXCEPT {target}) q;') or
                scalar(cursor, f'SELECT COUNT_BIG(*) FROM ({target} EXCEPT {expected}) q;')):
                raise RuntimeError(f'{spec.name}: fact reconciliation failed.')
            cursor.execute(f'DROP TABLE {spec.temp};')
            results.append(FactResult(spec.name, inserted, updated, actual))
        return tuple(results)
    finally:
        cursor.close()

# Independent grain-level totals, not cross-fact joins. Values remain Decimal.
METRICS = (
    ('item_price', 'SELECT SUM(price) FROM stg.order_items;', 'SELECT SUM(price) FROM dw.fact_order_item;', Decimal('13591643.70')),
    ('item_freight', 'SELECT SUM(freight_value) FROM stg.order_items;', 'SELECT SUM(freight_value) FROM dw.fact_order_item;', Decimal('2251909.54')),
    ('payment_value', 'SELECT SUM(payment_value) FROM stg.order_payments;', 'SELECT SUM(payment_value) FROM dw.fact_payment;', Decimal('16008872.12')),
    ('delivered_orders', "SELECT COUNT_BIG(*) FROM stg.orders WHERE order_status='delivered';", "SELECT COUNT_BIG(*) FROM dw.fact_order f JOIN dw.dim_order_status s ON s.order_status_key=f.order_status_key WHERE s.order_status='delivered';", 96478),
    ('delivered_merchandise', "SELECT SUM(i.price) FROM stg.order_items i JOIN stg.orders o ON o.order_id=i.order_id WHERE o.order_status='delivered';", "SELECT SUM(f.price) FROM dw.fact_order_item f JOIN dw.dim_order_status s ON s.order_status_key=f.order_status_key WHERE s.order_status='delivered';", Decimal('13221498.11')),
    ('delivered_freight', "SELECT SUM(i.freight_value) FROM stg.order_items i JOIN stg.orders o ON o.order_id=i.order_id WHERE o.order_status='delivered';", "SELECT SUM(f.freight_value) FROM dw.fact_order_item f JOIN dw.dim_order_status s ON s.order_status_key=f.order_status_key WHERE s.order_status='delivered';", Decimal('2198275.64')),
    ('orders_with_reviews', 'SELECT COUNT_BIG(DISTINCT order_id) FROM stg.order_reviews;', 'SELECT COUNT_BIG(*) FROM dw.fact_order WHERE latest_review_id IS NOT NULL;', 98673),
)


def reconcile_facts(connection):
    require_target(connection)
    cursor = connection.cursor()
    try:
        results = []
        for name, source, target, baseline in METRICS:
            left, right = scalar(cursor, source), scalar(cursor, target)
            if left != right or left != baseline:
                raise RuntimeError(f'{name}: staging={left}, fact={right}, baseline={baseline}.')
            results.append((name, right))
        return tuple(results)
    finally:
        cursor.close()


def load_facts(connection, batch_size=2000):
    if connection.autocommit:
        raise RuntimeError('Explicit target transaction required.')
    start = perf_counter()
    try:
        verify_full_snapshot(connection)
        quality = evaluate_quality(connection, batch_size)
        if quality.blocking:
            raise RuntimeError(f'Blocking staging findings: {quality.blocking}.')
        results = apply_facts(connection)
        metrics = reconcile_facts(connection)
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    return results, metrics, quality.warnings, perf_counter()-start


def self_test(connection):
    """Simulate one payment-installment change; roll back both stage and fact."""
    if connection.autocommit:
        raise RuntimeError('Explicit target transaction required.')
    require_target(connection)
    cursor = connection.cursor()
    try:
        row = cursor.execute('SELECT TOP (1) order_id, payment_sequential, payment_installments FROM dw.fact_payment WHERE payment_installments>0 ORDER BY order_id, payment_sequential;').fetchone()
        if row is None:
            raise RuntimeError('Load facts before self-test.')
        oid, seq, old = row
        new = 2 if old == 1 else 1
        cursor.execute('UPDATE stg.order_payments SET payment_installments=? WHERE order_id=? AND payment_sequential=?;', new, oid, seq)
        results = apply_facts(connection)
        payment = next(r for r in results if r.name == 'fact_payment')
        actual = cursor.execute('SELECT payment_installments FROM dw.fact_payment WHERE order_id=? AND payment_sequential=?;', oid, seq).fetchone()[0]
        if actual != new or payment.updated != 1 or sum(r.updated for r in results) != 1 or any(r.inserted for r in results):
            raise RuntimeError('Synthetic fact update failed.')
        reconcile_facts(connection)
    finally:
        cursor.close()
        connection.rollback()
    cursor = connection.cursor()
    try:
        for table in ('stg.order_payments', 'dw.fact_payment'):
            actual = cursor.execute(f'SELECT payment_installments FROM {table} WHERE order_id=? AND payment_sequential=?;', oid, seq).fetchone()[0]
            if actual != old:
                raise RuntimeError('Synthetic fact rollback verification failed.')
        reconcile_facts(connection)
    finally:
        cursor.close()
        connection.rollback()
