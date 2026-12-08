-- Project 4 / Phase 2.5: read-only source design validation.
-- Expected metadata from sql-business-analysis/sql/01_create_tables.sql.
-- Only SELECTs and session-local table variables; no persistent writes.
SET NOCOUNT ON;
IF DB_NAME() <> 'OlistBusinessAnalysis'
    THROW 51000, 'Run this script against OlistBusinessAnalysis only.', 1;

DECLARE @expected TABLE (table_name varchar(128), column_name varchar(128), sql_type varchar(40), is_nullable bit);
INSERT INTO @expected VALUES
    ('customers', 'customer_id', 'varchar(50)', 0),
    ('customers', 'customer_unique_id', 'varchar(50)', 0),
    ('customers', 'customer_zip_code_prefix', 'int', 1),
    ('customers', 'customer_city', 'varchar(100)', 1),
    ('customers', 'customer_state', 'char(2)', 1),
    ('orders', 'order_id', 'varchar(50)', 0),
    ('orders', 'customer_id', 'varchar(50)', 0),
    ('orders', 'order_status', 'varchar(30)', 0),
    ('orders', 'order_purchase_timestamp', 'datetime2(0)', 0),
    ('orders', 'order_approved_at', 'datetime2(0)', 1),
    ('orders', 'order_delivered_carrier_date', 'datetime2(0)', 1),
    ('orders', 'order_delivered_customer_date', 'datetime2(0)', 1),
    ('orders', 'order_estimated_delivery_date', 'datetime2(0)', 0),
    ('order_items', 'order_id', 'varchar(50)', 0),
    ('order_items', 'order_item_id', 'int', 0),
    ('order_items', 'product_id', 'varchar(50)', 0),
    ('order_items', 'seller_id', 'varchar(50)', 0),
    ('order_items', 'shipping_limit_date', 'datetime2(0)', 0),
    ('order_items', 'price', 'decimal(12,2)', 0),
    ('order_items', 'freight_value', 'decimal(12,2)', 0),
    ('order_payments', 'order_id', 'varchar(50)', 0),
    ('order_payments', 'payment_sequential', 'int', 0),
    ('order_payments', 'payment_type', 'varchar(30)', 1),
    ('order_payments', 'payment_installments', 'int', 1),
    ('order_payments', 'payment_value', 'decimal(12,2)', 1),
    ('order_reviews', 'review_row_id', 'bigint', 0),
    ('order_reviews', 'review_id', 'varchar(50)', 0),
    ('order_reviews', 'order_id', 'varchar(50)', 0),
    ('order_reviews', 'review_score', 'tinyint', 0),
    ('order_reviews', 'review_comment_title', 'nvarchar(500)', 1),
    ('order_reviews', 'review_comment_message', 'nvarchar(max)', 1),
    ('order_reviews', 'review_creation_date', 'datetime2(0)', 0),
    ('order_reviews', 'review_answer_timestamp', 'datetime2(0)', 0),
    ('product_category_translation', 'product_category_name', 'varchar(100)', 0),
    ('product_category_translation', 'product_category_name_english', 'varchar(100)', 1),
    ('products', 'product_id', 'varchar(50)', 0),
    ('products', 'product_category_name', 'varchar(100)', 1),
    ('products', 'product_name_length', 'int', 1),
    ('products', 'product_description_length', 'int', 1),
    ('products', 'product_photos_qty', 'int', 1),
    ('products', 'product_weight_g', 'decimal(12,2)', 1),
    ('products', 'product_length_cm', 'decimal(12,2)', 1),
    ('products', 'product_height_cm', 'decimal(12,2)', 1),
    ('products', 'product_width_cm', 'decimal(12,2)', 1),
    ('sellers', 'seller_id', 'varchar(50)', 0),
    ('sellers', 'seller_zip_code_prefix', 'int', 1),
    ('sellers', 'seller_city', 'varchar(100)', 1),
    ('sellers', 'seller_state', 'char(2)', 1),
    ('geolocation_zip', 'geolocation_zip_code_prefix', 'int', 0),
    ('geolocation_zip', 'representative_latitude', 'decimal(10,7)', 1),
    ('geolocation_zip', 'representative_longitude', 'decimal(10,7)', 1),
    ('geolocation_zip', 'geolocation_city', 'varchar(100)', 1),
    ('geolocation_zip', 'geolocation_state', 'char(2)', 1),
    ('geolocation_zip', 'source_row_count', 'int', 1);

DECLARE @actual TABLE (table_name varchar(128), column_name varchar(128), sql_type varchar(40), is_nullable bit);
INSERT INTO @actual
SELECT TABLE_NAME, COLUMN_NAME,
    CASE
        WHEN DATA_TYPE IN ('char','varchar','nchar','nvarchar','binary','varbinary')
            THEN DATA_TYPE + '(' + CASE WHEN CHARACTER_MAXIMUM_LENGTH = -1 THEN 'max' ELSE CAST(CHARACTER_MAXIMUM_LENGTH AS varchar(10)) END + ')'
        WHEN DATA_TYPE IN ('decimal','numeric')
            THEN DATA_TYPE + '(' + CAST(NUMERIC_PRECISION AS varchar(10)) + ',' + CAST(NUMERIC_SCALE AS varchar(10)) + ')'
        WHEN DATA_TYPE IN ('datetime2','datetimeoffset','time')
            THEN DATA_TYPE + '(' + CAST(DATETIME_PRECISION AS varchar(10)) + ')'
        ELSE DATA_TYPE
    END,
    CASE WHEN IS_NULLABLE = 'YES' THEN 1 ELSE 0 END
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_SCHEMA = 'core'
  AND TABLE_NAME IN (SELECT DISTINCT table_name FROM @expected);

DECLARE @differences TABLE (side varchar(30), table_name varchar(128), column_name varchar(128), sql_type varchar(40), is_nullable bit);
INSERT INTO @differences
SELECT 'Expected but not matched', d.* FROM (SELECT * FROM @expected EXCEPT SELECT * FROM @actual) AS d
UNION ALL
SELECT 'Actual but not matched', d.* FROM (SELECT * FROM @actual EXCEPT SELECT * FROM @expected) AS d;
SELECT (SELECT COUNT(*) FROM @expected) AS ExpectedColumns,
       (SELECT COUNT(*) FROM @actual) AS ActualColumns,
       (SELECT COUNT(*) FROM @differences) AS MetadataDifferences;
IF EXISTS (SELECT 1 FROM @differences)
BEGIN
    SELECT * FROM @differences;
    THROW 51001, 'Source column contract mismatch.', 1;
END;

DECLARE @keys TABLE (entity varchar(100), duplicate_key_groups bigint);
INSERT INTO @keys
SELECT 'customers', COUNT_BIG(*) FROM (SELECT customer_id FROM core.customers GROUP BY customer_id HAVING COUNT_BIG(*) > 1) AS duplicates
UNION ALL
SELECT 'orders', COUNT_BIG(*) FROM (SELECT order_id FROM core.orders GROUP BY order_id HAVING COUNT_BIG(*) > 1) AS duplicates
UNION ALL
SELECT 'order_items', COUNT_BIG(*) FROM (SELECT order_id, order_item_id FROM core.order_items GROUP BY order_id, order_item_id HAVING COUNT_BIG(*) > 1) AS duplicates
UNION ALL
SELECT 'order_payments', COUNT_BIG(*) FROM (SELECT order_id, payment_sequential FROM core.order_payments GROUP BY order_id, payment_sequential HAVING COUNT_BIG(*) > 1) AS duplicates
UNION ALL
SELECT 'order_reviews', COUNT_BIG(*) FROM (SELECT review_row_id FROM core.order_reviews GROUP BY review_row_id HAVING COUNT_BIG(*) > 1) AS duplicates
UNION ALL
SELECT 'products', COUNT_BIG(*) FROM (SELECT product_id FROM core.products GROUP BY product_id HAVING COUNT_BIG(*) > 1) AS duplicates
UNION ALL
SELECT 'sellers', COUNT_BIG(*) FROM (SELECT seller_id FROM core.sellers GROUP BY seller_id HAVING COUNT_BIG(*) > 1) AS duplicates
UNION ALL
SELECT 'geolocation_zip', COUNT_BIG(*) FROM (SELECT geolocation_zip_code_prefix FROM core.geolocation_zip GROUP BY geolocation_zip_code_prefix HAVING COUNT_BIG(*) > 1) AS duplicates
UNION ALL
SELECT 'product_category_translation', COUNT_BIG(*) FROM (SELECT product_category_name FROM core.product_category_translation GROUP BY product_category_name HAVING COUNT_BIG(*) > 1) AS duplicates
UNION ALL
SELECT 'review_id + order_id', COUNT_BIG(*) FROM (SELECT review_id, order_id FROM core.order_reviews GROUP BY review_id, order_id HAVING COUNT_BIG(*) > 1) AS duplicates;
SELECT * FROM @keys ORDER BY entity;
IF EXISTS (SELECT 1 FROM @keys WHERE duplicate_key_groups > 0)
    THROW 51002, 'Duplicate source business keys detected.', 1;

DECLARE @refs TABLE (relationship varchar(100), orphan_rows bigint);
INSERT INTO @refs
SELECT 'orders.customer_id', COUNT_BIG(*) FROM core.orders AS c LEFT JOIN core.customers AS p ON c.customer_id = p.customer_id WHERE p.customer_id IS NULL
UNION ALL
SELECT 'order_items.order_id', COUNT_BIG(*) FROM core.order_items AS c LEFT JOIN core.orders AS p ON c.order_id = p.order_id WHERE p.order_id IS NULL
UNION ALL
SELECT 'order_items.product_id', COUNT_BIG(*) FROM core.order_items AS c LEFT JOIN core.products AS p ON c.product_id = p.product_id WHERE p.product_id IS NULL
UNION ALL
SELECT 'order_items.seller_id', COUNT_BIG(*) FROM core.order_items AS c LEFT JOIN core.sellers AS p ON c.seller_id = p.seller_id WHERE p.seller_id IS NULL
UNION ALL
SELECT 'order_payments.order_id', COUNT_BIG(*) FROM core.order_payments AS c LEFT JOIN core.orders AS p ON c.order_id = p.order_id WHERE p.order_id IS NULL
UNION ALL
SELECT 'order_reviews.order_id', COUNT_BIG(*) FROM core.order_reviews AS c LEFT JOIN core.orders AS p ON c.order_id = p.order_id WHERE p.order_id IS NULL;
SELECT * FROM @refs ORDER BY relationship;
IF EXISTS (SELECT 1 FROM @refs WHERE orphan_rows > 0)
    THROW 51003, 'Required source relationship has orphan rows.', 1;

DECLARE @dates TABLE (date_role varchar(100), first_date date, last_date date);
INSERT INTO @dates
SELECT 'order_purchase_timestamp', MIN(CAST(order_purchase_timestamp AS date)), MAX(CAST(order_purchase_timestamp AS date)) FROM core.orders
UNION ALL
SELECT 'order_approved_at', MIN(CAST(order_approved_at AS date)), MAX(CAST(order_approved_at AS date)) FROM core.orders
UNION ALL
SELECT 'order_delivered_carrier_date', MIN(CAST(order_delivered_carrier_date AS date)), MAX(CAST(order_delivered_carrier_date AS date)) FROM core.orders
UNION ALL
SELECT 'order_delivered_customer_date', MIN(CAST(order_delivered_customer_date AS date)), MAX(CAST(order_delivered_customer_date AS date)) FROM core.orders
UNION ALL
SELECT 'order_estimated_delivery_date', MIN(CAST(order_estimated_delivery_date AS date)), MAX(CAST(order_estimated_delivery_date AS date)) FROM core.orders
UNION ALL
SELECT 'shipping_limit_date', MIN(CAST(shipping_limit_date AS date)), MAX(CAST(shipping_limit_date AS date)) FROM core.order_items
UNION ALL
SELECT 'review_creation_date', MIN(CAST(review_creation_date AS date)), MAX(CAST(review_creation_date AS date)) FROM core.order_reviews
UNION ALL
SELECT 'review_answer_timestamp', MIN(CAST(review_answer_timestamp AS date)), MAX(CAST(review_answer_timestamp AS date)) FROM core.order_reviews;
SELECT * FROM @dates ORDER BY date_role;
SELECT DATEFROMPARTS(YEAR(MIN(first_date)), 1, 1) AS CalendarStart,
       DATEFROMPARTS(YEAR(MAX(last_date)), 12, 31) AS CalendarEnd
FROM @dates;

SELECT COUNT_BIG(*) AS SourceReviewRows,
       COUNT(DISTINCT order_id) AS OrdersWithReviews,
       COUNT_BIG(*) - COUNT(DISTINCT order_id) AS RowsExcludedByLatestReviewSelection
FROM core.order_reviews;

PRINT 'PASS: Source column contract, key uniqueness and required relationships.';
