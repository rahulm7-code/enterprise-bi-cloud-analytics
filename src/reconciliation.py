"""Reproduce the original Olist executive KPI summary on source and warehouse.
Source uses the published analytics views; target uses only dimensional tables.
Compare at original report precision (2 decimals for rates/averages, exact counts).
"""
from decimal import Decimal
from .config import SOURCE_DATABASE, TARGET_DATABASE

SCOPE = 'SOURCE_WAREHOUSE_KPI_PRECOMMIT'

# These are intentionally separate input relations, at the original analysis grain.
SOURCE = {
    'financial': "SELECT merchandise_value, freight_value, item_count FROM analytics.order_financials WHERE order_status='delivered'",
    'customer': "SELECT c.customer_unique_id,o.order_id,o.order_purchase_timestamp FROM core.orders o JOIN core.customers c ON c.customer_id=o.customer_id WHERE o.order_status='delivered'",
    'delivery': 'SELECT order_id,delivery_days,on_time_flag,delivery_segment FROM analytics.delivery_performance',
    'reviews': 'SELECT d.*,r.review_score FROM analytics.delivery_performance d LEFT JOIN analytics.order_latest_review r ON r.order_id=d.order_id',
    'shipping': '''SELECT d.delivery_days,d.on_time_flag,s.any_shipping_limit_breach FROM analytics.delivery_performance d JOIN
        (SELECT i.order_id,MAX(CASE WHEN o.order_delivered_carrier_date>i.shipping_limit_date THEN 1 ELSE 0 END) AS any_shipping_limit_breach
         FROM core.order_items i JOIN core.orders o ON o.order_id=i.order_id
         JOIN analytics.delivery_performance p ON p.order_id=i.order_id
         WHERE o.order_delivered_carrier_date IS NOT NULL GROUP BY i.order_id) s ON s.order_id=d.order_id''',
}
TARGET = {
    'financial': '''SELECT SUM(i.price) AS merchandise_value,SUM(i.freight_value) AS freight_value,COUNT(i.order_item_id) AS item_count
        FROM dw.fact_order_item i JOIN dw.dim_order_status s ON s.order_status_key=i.order_status_key
        WHERE s.order_status='delivered' GROUP BY i.order_id''',
    'customer': "SELECT c.customer_unique_id,o.order_id,o.order_purchase_timestamp FROM dw.fact_order o JOIN dw.dim_customer c ON c.customer_key=o.customer_key JOIN dw.dim_order_status s ON s.order_status_key=o.order_status_key WHERE s.order_status='delivered'",
    'delivery': 'SELECT order_id,delivery_days,CONVERT(int,on_time_flag) AS on_time_flag,delivery_segment FROM dw.fact_order WHERE on_time_flag IS NOT NULL',
    'reviews': 'SELECT order_id,delivery_days,CONVERT(int,on_time_flag) AS on_time_flag,delivery_segment,latest_review_score AS review_score FROM dw.fact_order WHERE on_time_flag IS NOT NULL',
    'shipping': 'SELECT delivery_days,CONVERT(int,on_time_flag) AS on_time_flag,CONVERT(int,any_shipping_limit_breach) AS any_shipping_limit_breach FROM dw.fact_order WHERE on_time_flag IS NOT NULL AND any_shipping_limit_breach IS NOT NULL',
}

def queries(rel):
    """Each SQL result is one row with explicitly named numeric metrics."""
    yield f'''WITH q AS ({rel['financial']}) SELECT COUNT(*) AS commercial_delivered_orders,
        CAST(SUM(merchandise_value) AS decimal(18,2)) AS delivered_merchandise_revenue,
        CAST(SUM(freight_value) AS decimal(18,2)) AS delivered_freight_value,
        CAST(AVG(merchandise_value) AS decimal(18,2)) AS average_order_value,
        CAST(AVG(CAST(item_count AS decimal(18,2))) AS decimal(10,2)) AS average_items_per_order,
        CAST(SUM(freight_value)/NULLIF(SUM(merchandise_value),0)*100 AS decimal(10,2)) AS freight_to_revenue_pct FROM q;'''
    customer_cte = f'''WITH q AS ({rel['customer']}), ranked AS (
        SELECT *,ROW_NUMBER() OVER(PARTITION BY customer_unique_id ORDER BY order_purchase_timestamp,order_id) rn FROM q),
        customers AS (SELECT customer_unique_id,COUNT(*) n,MAX(CASE WHEN rn=1 THEN order_purchase_timestamp END) first_purchase,
        MAX(CASE WHEN rn=2 THEN order_purchase_timestamp END) second_purchase FROM ranked GROUP BY customer_unique_id),
        win AS (SELECT MAX(order_purchase_timestamp) dataset_end FROM q)'''
    yield customer_cte + ''' SELECT COUNT(*) AS customers_with_delivered_orders,
        SUM(CASE WHEN n>=2 THEN 1 ELSE 0 END) AS repeat_customers,
        CAST(SUM(CASE WHEN n>=2 THEN 1 ELSE 0 END)*100.0/NULLIF(COUNT(*),0) AS decimal(10,2)) AS repeat_customer_rate_pct,
        SUM(CASE WHEN first_purchase<=DATEADD(day,-90,dataset_end) THEN 1 ELSE 0 END) AS eligible_90_day_customers,
        SUM(CASE WHEN first_purchase<=DATEADD(day,-90,dataset_end) AND second_purchase<=DATEADD(day,90,first_purchase) THEN 1 ELSE 0 END) AS repeat_within_90_days,
        CAST(SUM(CASE WHEN first_purchase<=DATEADD(day,-90,dataset_end) AND second_purchase<=DATEADD(day,90,first_purchase) THEN 1 ELSE 0 END)*100.0/
        NULLIF(SUM(CASE WHEN first_purchase<=DATEADD(day,-90,dataset_end) THEN 1 ELSE 0 END),0) AS decimal(10,2)) AS repeat_90_day_rate_pct FROM customers CROSS JOIN win;'''
    yield customer_cte + ''', days AS (SELECT DATEDIFF(day,first_purchase,second_purchase) AS days_to_second FROM customers WHERE second_purchase IS NOT NULL)
        SELECT DISTINCT CAST(AVG(CAST(days_to_second AS decimal(18,2))) OVER() AS decimal(10,2)) AS average_days_to_second_purchase,
        CAST(PERCENTILE_CONT(0.5) WITHIN GROUP(ORDER BY days_to_second) OVER() AS decimal(10,2)) AS median_days_to_second_purchase FROM days;'''
    yield f'''WITH q AS ({rel['delivery']}) SELECT COUNT(*) AS delivered_orders_with_timing,
        SUM(on_time_flag) AS on_time_orders,
        CAST(SUM(on_time_flag)*100.0/NULLIF(COUNT(*),0) AS decimal(10,2)) AS on_time_delivery_rate_pct,
        CAST(AVG(CAST(delivery_days AS decimal(18,2))) AS decimal(10,2)) AS average_delivery_days,
        SUM(CASE WHEN delivery_segment='8+ Days Late' THEN 1 ELSE 0 END) AS orders_8_plus_days_late,
        CAST(SUM(CASE WHEN delivery_segment='8+ Days Late' THEN 1 ELSE 0 END)*100.0/NULLIF(COUNT(*),0) AS decimal(10,2)) AS orders_8_plus_days_late_pct FROM q;'''
    yield f'''WITH q AS ({rel['reviews']}) SELECT COUNT(review_score) AS reviewed_delivered_orders,
        CAST(COUNT(review_score)*100.0/NULLIF(COUNT(*),0) AS decimal(10,2)) AS review_coverage_pct,
        CAST(AVG(CAST(review_score AS decimal(10,2))) AS decimal(10,2)) AS average_review_score,
        CAST(SUM(CASE WHEN review_score IN (1,2) THEN 1 ELSE 0 END)*100.0/NULLIF(COUNT(review_score),0) AS decimal(10,2)) AS low_review_rate_pct FROM q;'''
    yield f'''WITH q AS ({rel['reviews']}) SELECT
        CAST(AVG(CASE WHEN delivery_segment='Early' THEN CAST(review_score AS decimal(10,2)) END) AS decimal(10,2)) AS early_delivery_avg_review,
        CAST(AVG(CASE WHEN delivery_segment='8+ Days Late' THEN CAST(review_score AS decimal(10,2)) END) AS decimal(10,2)) AS eight_plus_days_late_avg_review,
        CAST(SUM(CASE WHEN delivery_segment='Early' AND review_score IN (1,2) THEN 1 ELSE 0 END)*100.0/NULLIF(SUM(CASE WHEN delivery_segment='Early' THEN 1 ELSE 0 END),0) AS decimal(10,2)) AS early_delivery_low_review_rate_pct,
        CAST(SUM(CASE WHEN delivery_segment='8+ Days Late' AND review_score IN (1,2) THEN 1 ELSE 0 END)*100.0/NULLIF(SUM(CASE WHEN delivery_segment='8+ Days Late' THEN 1 ELSE 0 END),0) AS decimal(10,2)) AS eight_plus_days_late_low_review_rate_pct FROM q WHERE review_score IS NOT NULL;'''
    fields=[]
    for flag,label in ((1,'breached'),(0,'within_limit')):
        fields.extend((f'SUM(CASE WHEN any_shipping_limit_breach={flag} THEN 1 ELSE 0 END) AS shipping_{label}_orders',
          f'CAST(SUM(CASE WHEN any_shipping_limit_breach={flag} AND on_time_flag=0 THEN 1 ELSE 0 END)*100.0/NULLIF(SUM(CASE WHEN any_shipping_limit_breach={flag} THEN 1 ELSE 0 END),0) AS decimal(10,2)) AS shipping_{label}_late_rate_pct',
          f'CAST(AVG(CASE WHEN any_shipping_limit_breach={flag} THEN CAST(delivery_days AS decimal(18,2)) END) AS decimal(10,2)) AS shipping_{label}_avg_delivery_days'))
    yield f"WITH q AS ({rel['shipping']}) SELECT {', '.join(fields)} FROM q;"

KPI_COUNT=34

class KPIReconciliationError(RuntimeError):
    pass


def read_metrics(connection, role):
    if role not in ('source','target'):
        raise ValueError('Unknown role.')
    expected, rel = (SOURCE_DATABASE,SOURCE) if role=='source' else (TARGET_DATABASE,TARGET)
    cursor=connection.cursor()
    try:
        if cursor.execute('SELECT DB_NAME();').fetchone()[0]!=expected:
            raise ValueError('Incorrect reconciliation database context.')
        result={}
        for sql in queries(rel):
            cursor.execute(sql)
            names=[c[0] for c in cursor.description]
            row=cursor.fetchone()
            if row is None or cursor.fetchone() is not None or len(row)!=len(names):
                raise KPIReconciliationError('Expected one metric row per query.')
            for name,value in zip(names,row):
                if name in result or type(value) not in (int,Decimal):
                    raise KPIReconciliationError(f'Missing, duplicate or nonnumeric metric: {name}')
                result[name]=Decimal(value)
        if len(result)!=KPI_COUNT:
            raise KPIReconciliationError(f'Expected {KPI_COUNT} metrics, got {len(result)}.')
        return result
    finally:
        cursor.close()


def compare_kpis(source,target):
    left,right=read_metrics(source,'source'),read_metrics(target,'target')
    if left.keys()!=right.keys():
        raise KPIReconciliationError('Source and warehouse metric names differ.')
    return tuple((name,value,right[name]) for name,value in left.items())


def require_match(comparisons):
    failed=[f'{name}: source={left}, target={right}' for name,left,right in comparisons if left!=right]
    if failed:
        raise KPIReconciliationError('KPI mismatch: '+'; '.join(failed))
