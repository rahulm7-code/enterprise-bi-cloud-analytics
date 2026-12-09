"""Read-only staging quality rules. SQL rule definitions are fixed, not user input."""
from dataclasses import dataclass
from .config import TARGET_DATABASE
from .source_contract import TABLES


@dataclass(frozen=True)
class Rule:
    rule_id: str
    entity: str
    severity: str
    disposition: str
    detail: str
    sql: str


@dataclass(frozen=True)
class Finding:
    rule_id: str
    source_entity: str
    business_key: str | None
    severity: str
    observed_detail: str
    disposition: str


@dataclass(frozen=True)
class QualityResult:
    counts: dict[str, int]
    findings: tuple[Finding, ...]

    @property
    def blocking(self):
        return sum(f.severity == 'ERROR' for f in self.findings)

    @property
    def warnings(self):
        return sum(f.severity == 'WARNING' for f in self.findings)


def key_expr(columns, alias='s'):
    parts = [f"COALESCE(CONVERT(nvarchar(100), {alias}.[{c}]), N'<NULL>')" for c in columns]
    return ' + N\'|\' + '.join(parts)


KEYS = (
    ('customers', ('customer_id',)), ('orders', ('order_id',)),
    ('order_items', ('order_id', 'order_item_id')),
    ('order_payments', ('order_id', 'payment_sequential')),
    ('order_reviews', ('review_row_id',)),
    ('order_reviews', ('review_id', 'order_id')),
    ('products', ('product_id',)), ('sellers', ('seller_id',)),
    ('geolocation_zip', ('geolocation_zip_code_prefix',)),
    ('product_category_translation', ('product_category_name',)),
)
RELATIONSHIPS = (
    ('orders', 'customer_id', 'customers', 'customer_id', ('order_id',)),
    ('order_items', 'order_id', 'orders', 'order_id', ('order_id','order_item_id')),
    ('order_items', 'product_id', 'products', 'product_id', ('order_id','order_item_id')),
    ('order_items', 'seller_id', 'sellers', 'seller_id', ('order_id','order_item_id')),
    ('order_payments', 'order_id', 'orders', 'order_id', ('order_id','payment_sequential')),
    ('order_reviews', 'order_id', 'orders', 'order_id', ('review_row_id',)),
)
REQUIRED_TEXT = (
    ('customers', ('customer_id',), ('customer_id','customer_unique_id')),
    ('orders', ('order_id',), ('order_id','customer_id','order_status')),
    ('order_items', ('order_id','order_item_id'), ('order_id','product_id','seller_id')),
    ('order_payments', ('order_id','payment_sequential'), ('order_id',)),
    ('order_reviews', ('review_row_id',), ('review_id','order_id')),
    ('products', ('product_id',), ('product_id',)),
    ('sellers', ('seller_id',), ('seller_id',)),
    ('product_category_translation', ('product_category_name',), ('product_category_name',)),
)


def _rule(rule_id, entity, keys, predicate, detail, severity='WARNING', disposition='REVIEW_REQUIRED'):
    return Rule(rule_id, entity, severity, disposition, detail,
                f'SELECT {key_expr(keys)} FROM stg.[{entity}] AS s WHERE {predicate};')


def _build_rules():
    rules = []
    for i, (table, keys) in enumerate(KEYS, 1):
        group = ', '.join(f's.[{c}]' for c in keys)
        rules.append(Rule(f'DQ-DUP-{i:02}', table, 'ERROR', 'BLOCKED',
                          'Duplicate business key group: ' + ', '.join(keys),
                          f'SELECT {key_expr(keys)} FROM stg.[{table}] AS s GROUP BY {group} HAVING COUNT_BIG(*) > 1;'))
    for i, (table, col, parent, parent_col, keys) in enumerate(RELATIONSHIPS, 1):
        rules.append(_rule(f'DQ-FK-{i:02}', table, keys,
                           f'NOT EXISTS (SELECT 1 FROM stg.[{parent}] AS p WHERE p.[{parent_col}] = s.[{col}])',
                           f'Missing required parent {parent}.{parent_col} for {col}', 'ERROR', 'BLOCKED'))
    for i, (table, keys, columns) in enumerate(REQUIRED_TEXT, 1):
        predicate = ' OR '.join(f"NULLIF(LTRIM(RTRIM(s.[{c}])), '') IS NULL" for c in columns)
        rules.append(_rule(f'DQ-KEY-{i:02}', table, keys, predicate,
                           'Missing or blank required text key/status: ' + ', '.join(columns), 'ERROR', 'BLOCKED'))
    rules.extend([
        _rule('DQ-DATE-01', 'orders', ('order_id',),
              'NOT EXISTS (SELECT 1 FROM dw.dim_date AS d WHERE d.calendar_date = CAST(s.order_purchase_timestamp AS date))',
              'Purchase date has no calendar member', 'ERROR', 'BLOCKED'),
        _rule('DQ-REVIEW-01', 'order_reviews', ('review_row_id',),
              's.review_score IS NULL OR s.review_score NOT BETWEEN 1 AND 5',
              'Review score outside required 1-5 range', 'ERROR', 'BLOCKED'),
        _rule('DQ-TIME-01', 'orders', ('order_id',),
              "s.order_status = 'delivered' AND s.order_delivered_customer_date IS NULL", 'Delivered order has no actual delivery timestamp'),
        _rule('DQ-TIME-02', 'orders', ('order_id',),
              's.order_approved_at < s.order_purchase_timestamp', 'Approval precedes purchase'),
        _rule('DQ-TIME-03', 'orders', ('order_id',),
              's.order_delivered_carrier_date < s.order_purchase_timestamp', 'Carrier handoff precedes purchase'),
        _rule('DQ-TIME-04', 'orders', ('order_id',),
              's.order_delivered_customer_date < s.order_purchase_timestamp', 'Customer delivery precedes purchase'),
        _rule('DQ-TIME-05', 'orders', ('order_id',),
              's.order_delivered_customer_date < s.order_delivered_carrier_date', 'Customer delivery precedes carrier handoff'),
        _rule('DQ-TIME-06', 'orders', ('order_id',),
              's.order_estimated_delivery_date < s.order_purchase_timestamp', 'Estimated delivery precedes purchase'),
        _rule('DQ-TIME-07', 'order_items', ('order_id','order_item_id'),
              'EXISTS (SELECT 1 FROM stg.orders AS o WHERE o.order_id=s.order_id AND (s.shipping_limit_date < o.order_purchase_timestamp OR DATEDIFF(DAY,o.order_purchase_timestamp,s.shipping_limit_date)>365))',
              'Shipping limit precedes purchase or is more than 365 calendar days later (review heuristic)'),
        _rule('DQ-TIME-08', 'order_reviews', ('review_row_id',),
              's.review_answer_timestamp < s.review_creation_date', 'Review answer precedes creation'),
        _rule('DQ-PAY-01', 'order_payments', ('order_id','payment_sequential'),
              's.payment_value IS NULL OR s.payment_value <= 0', 'Missing or nonpositive payment value'),
        _rule('DQ-PAY-02', 'order_payments', ('order_id','payment_sequential'),
              's.payment_installments IS NULL OR s.payment_installments < 1', 'Missing or nonpositive installment count'),
        _rule('DQ-PAY-03', 'order_payments', ('order_id','payment_sequential'),
              "NULLIF(LTRIM(RTRIM(s.payment_type)), '') IS NULL", 'Missing payment type; map to reserved key 0', disposition='RETAINED'),
        _rule('DQ-ITEM-01', 'order_items', ('order_id','order_item_id'),
              's.price < 0 OR s.freight_value < 0', 'Negative merchandise or freight amount'),
        _rule('DQ-CAT-01', 'products', ('product_id',),
              "NULLIF(LTRIM(RTRIM(s.product_category_name)), '') IS NULL", 'Missing original product category', disposition='RETAINED'),
        _rule('DQ-CAT-02', 'products', ('product_id',),
              "NULLIF(LTRIM(RTRIM(s.product_category_name)), '') IS NOT NULL AND NOT EXISTS (SELECT 1 FROM stg.product_category_translation AS t WHERE t.product_category_name=s.product_category_name AND NULLIF(LTRIM(RTRIM(t.product_category_name_english)), '') IS NOT NULL)",
              'Product category has no English translation', disposition='RETAINED'),
        _rule('DQ-GEO-01', 'geolocation_zip', ('geolocation_zip_code_prefix',),
              's.representative_latitude IS NULL OR s.representative_longitude IS NULL OR s.representative_latitude NOT BETWEEN -35 AND 6 OR s.representative_longitude NOT BETWEEN -75 AND -28',
              'ZIP representative missing or outside original geographic plausibility bounds'),
        _rule('DQ-GEO-02', 'customers', ('customer_id',),
              'NOT EXISTS (SELECT 1 FROM stg.geolocation_zip AS g WHERE g.geolocation_zip_code_prefix=s.customer_zip_code_prefix)', 'Customer ZIP has no representative', disposition='RETAINED'),
        _rule('DQ-GEO-03', 'sellers', ('seller_id',),
              'NOT EXISTS (SELECT 1 FROM stg.geolocation_zip AS g WHERE g.geolocation_zip_code_prefix=s.seller_zip_code_prefix)', 'Seller ZIP has no representative', disposition='RETAINED'),
    ])
    return tuple(rules)


RULES = _build_rules()


def require_target(connection):
    cursor = connection.cursor()
    try:
        if cursor.execute('SELECT DB_NAME();').fetchone()[0] != TARGET_DATABASE:
            raise RuntimeError('Incorrect target database context.')
    finally:
        cursor.close()


def verify_full_snapshot(connection):
    """Standalone full-snapshot gate; not used for partial incremental batches."""
    require_target(connection)
    cursor = connection.cursor()
    try:
        for name, spec in TABLES.items():
            actual = cursor.execute(f'SELECT COUNT_BIG(*) FROM stg.[{name}];').fetchone()[0]
            if actual != spec.baseline_rows:
                raise RuntimeError(f'Staging baseline mismatch for {name}: {actual} != {spec.baseline_rows}')
    finally:
        cursor.close()


def evaluate_quality(connection, batch_size=2000):
    """Return per-key findings for later audit persistence. No writes or commits.

    Duplicates count groups; other rules count matching rows. Counts may overlap.
    Caller must isolate staging from concurrent changes during evaluation.
    """
    if type(batch_size) is not int or batch_size < 1:
        raise ValueError('batch_size must be a positive integer.')
    require_target(connection)
    counts, findings = {}, []
    cursor = connection.cursor()
    try:
        for rule in RULES:
            cursor.execute(rule.sql)
            count = 0
            while rows := cursor.fetchmany(batch_size):
                for row in rows:
                    findings.append(Finding(rule.rule_id, rule.entity, row[0], rule.severity, rule.detail, rule.disposition))
                    count += 1
            counts[rule.rule_id] = count
    finally:
        cursor.close()
    return QualityResult(counts, tuple(findings))
