-- Project 4 / Step 3.2: create source-aligned landing tables.
-- FR-02, FR-08, NFR-01, NFR-02, NFR-05.
-- Source contract: tests/validate_source_design.sql (54 columns).
-- Run with sqlcmd -d OlistEnterpriseDW -b -i sql\02_create_staging.sql.
-- No source writes, destructive DDL, or data loading.
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF DB_NAME() <> N'OlistEnterpriseDW'
    THROW 51010, 'Run this script against OlistEnterpriseDW only.', 1;
IF SCHEMA_ID(N'stg') IS NULL
    THROW 51011, 'Missing stg schema. Run 01_create_warehouse.sql first.', 1;

BEGIN TRY
    BEGIN TRANSACTION;

    IF OBJECT_ID(N'stg.customers', N'U') IS NULL
    BEGIN
        CREATE TABLE [stg].[customers]
        (
            [customer_id] VARCHAR(50) NOT NULL,
            [customer_unique_id] VARCHAR(50) NOT NULL,
            [customer_zip_code_prefix] INT NULL,
            [customer_city] VARCHAR(100) NULL,
            [customer_state] CHAR(2) NULL
        );
        PRINT 'Created stg.customers.';
    END
    ELSE
        PRINT 'Retained stg.customers.';

    IF OBJECT_ID(N'stg.orders', N'U') IS NULL
    BEGIN
        CREATE TABLE [stg].[orders]
        (
            [order_id] VARCHAR(50) NOT NULL,
            [customer_id] VARCHAR(50) NOT NULL,
            [order_status] VARCHAR(30) NOT NULL,
            [order_purchase_timestamp] DATETIME2(0) NOT NULL,
            [order_approved_at] DATETIME2(0) NULL,
            [order_delivered_carrier_date] DATETIME2(0) NULL,
            [order_delivered_customer_date] DATETIME2(0) NULL,
            [order_estimated_delivery_date] DATETIME2(0) NOT NULL
        );
        PRINT 'Created stg.orders.';
    END
    ELSE
        PRINT 'Retained stg.orders.';

    IF OBJECT_ID(N'stg.order_items', N'U') IS NULL
    BEGIN
        CREATE TABLE [stg].[order_items]
        (
            [order_id] VARCHAR(50) NOT NULL,
            [order_item_id] INT NOT NULL,
            [product_id] VARCHAR(50) NOT NULL,
            [seller_id] VARCHAR(50) NOT NULL,
            [shipping_limit_date] DATETIME2(0) NOT NULL,
            [price] DECIMAL(12,2) NOT NULL,
            [freight_value] DECIMAL(12,2) NOT NULL
        );
        PRINT 'Created stg.order_items.';
    END
    ELSE
        PRINT 'Retained stg.order_items.';

    IF OBJECT_ID(N'stg.order_payments', N'U') IS NULL
    BEGIN
        CREATE TABLE [stg].[order_payments]
        (
            [order_id] VARCHAR(50) NOT NULL,
            [payment_sequential] INT NOT NULL,
            [payment_type] VARCHAR(30) NULL,
            [payment_installments] INT NULL,
            [payment_value] DECIMAL(12,2) NULL
        );
        PRINT 'Created stg.order_payments.';
    END
    ELSE
        PRINT 'Retained stg.order_payments.';

    IF OBJECT_ID(N'stg.order_reviews', N'U') IS NULL
    BEGIN
        CREATE TABLE [stg].[order_reviews]
        (
            [review_row_id] BIGINT NOT NULL,
            [review_id] VARCHAR(50) NOT NULL,
            [order_id] VARCHAR(50) NOT NULL,
            [review_score] TINYINT NOT NULL,
            [review_comment_title] NVARCHAR(500) NULL,
            [review_comment_message] NVARCHAR(MAX) NULL,
            [review_creation_date] DATETIME2(0) NOT NULL,
            [review_answer_timestamp] DATETIME2(0) NOT NULL
        );
        PRINT 'Created stg.order_reviews.';
    END
    ELSE
        PRINT 'Retained stg.order_reviews.';

    IF OBJECT_ID(N'stg.product_category_translation', N'U') IS NULL
    BEGIN
        CREATE TABLE [stg].[product_category_translation]
        (
            [product_category_name] VARCHAR(100) NOT NULL,
            [product_category_name_english] VARCHAR(100) NULL
        );
        PRINT 'Created stg.product_category_translation.';
    END
    ELSE
        PRINT 'Retained stg.product_category_translation.';

    IF OBJECT_ID(N'stg.products', N'U') IS NULL
    BEGIN
        CREATE TABLE [stg].[products]
        (
            [product_id] VARCHAR(50) NOT NULL,
            [product_category_name] VARCHAR(100) NULL,
            [product_name_length] INT NULL,
            [product_description_length] INT NULL,
            [product_photos_qty] INT NULL,
            [product_weight_g] DECIMAL(12,2) NULL,
            [product_length_cm] DECIMAL(12,2) NULL,
            [product_height_cm] DECIMAL(12,2) NULL,
            [product_width_cm] DECIMAL(12,2) NULL
        );
        PRINT 'Created stg.products.';
    END
    ELSE
        PRINT 'Retained stg.products.';

    IF OBJECT_ID(N'stg.sellers', N'U') IS NULL
    BEGIN
        CREATE TABLE [stg].[sellers]
        (
            [seller_id] VARCHAR(50) NOT NULL,
            [seller_zip_code_prefix] INT NULL,
            [seller_city] VARCHAR(100) NULL,
            [seller_state] CHAR(2) NULL
        );
        PRINT 'Created stg.sellers.';
    END
    ELSE
        PRINT 'Retained stg.sellers.';

    IF OBJECT_ID(N'stg.geolocation_zip', N'U') IS NULL
    BEGIN
        CREATE TABLE [stg].[geolocation_zip]
        (
            [geolocation_zip_code_prefix] INT NOT NULL,
            [representative_latitude] DECIMAL(10,7) NULL,
            [representative_longitude] DECIMAL(10,7) NULL,
            [geolocation_city] VARCHAR(100) NULL,
            [geolocation_state] CHAR(2) NULL,
            [source_row_count] INT NULL
        );
        PRINT 'Created stg.geolocation_zip.';
    END
    ELSE
        PRINT 'Retained stg.geolocation_zip.';

    -- Validate the resulting structure, including tables retained on reruns.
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
    WHERE TABLE_SCHEMA = 'stg'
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
        THROW 51001, 'Staging column contract mismatch.', 1;
    END;

    DECLARE @table_count int, @identity_count int, @constraint_count int;
    SELECT @table_count = COUNT(*)
    FROM sys.tables WHERE schema_id = SCHEMA_ID(N'stg');

    SELECT @identity_count = COUNT(*)
    FROM sys.identity_columns AS c
    JOIN sys.tables AS t ON t.object_id = c.object_id
    WHERE t.schema_id = SCHEMA_ID(N'stg');

    SELECT @constraint_count = COUNT(*)
    FROM sys.objects AS o
    JOIN sys.tables AS t ON t.object_id = o.parent_object_id
    WHERE t.schema_id = SCHEMA_ID(N'stg')
      AND o.type IN ('PK', 'UQ', 'F', 'C', 'D');

    SELECT @table_count AS StagingTables,
           @identity_count AS IdentityColumns,
           @constraint_count AS LandingConstraints;

    IF @table_count <> 9 OR @identity_count <> 0 OR @constraint_count <> 0
        THROW 51012, 'Staging table, identity or constraint contract mismatch.', 1;

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;

PRINT 'PASS: Nine staging tables and 54 source-aligned columns verified.';
GO
