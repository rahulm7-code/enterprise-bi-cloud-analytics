/*
Project 4 - Enterprise Business Intelligence & Cloud Analytics
Step 3.3 - Create the six dimensional warehouse tables.
Contract: docs/source_to_target_mapping.md, section 3.
Requirements: FR-03, FR-04, FR-05, NFR-01, NFR-02, NFR-05.
Run against OlistEnterpriseDW using sqlcmd -b.
No data loading, source writes, DROP, DELETE or TRUNCATE.
*/
SET NOCOUNT ON;
SET XACT_ABORT ON;
-- Required session options for filtered indexes.
SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET ARITHABORT ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET QUOTED_IDENTIFIER ON;
SET NUMERIC_ROUNDABORT OFF;

IF DB_NAME() <> N'OlistEnterpriseDW'
    THROW 51020, 'Incorrect database context; dimension creation stopped.', 1;
IF SCHEMA_ID(N'dw') IS NULL
    THROW 51021, 'Required dw schema is missing. Run 01_create_warehouse.sql.', 1;

BEGIN TRY
    BEGIN TRANSACTION;

    IF OBJECT_ID(N'dw.dim_date', N'U') IS NULL
    BEGIN
        CREATE TABLE dw.dim_date
        (
            date_key INT NOT NULL,
            calendar_date DATE NOT NULL,
            calendar_year SMALLINT NOT NULL,
            calendar_quarter TINYINT NOT NULL,
            month_number TINYINT NOT NULL,
            day_of_month TINYINT NOT NULL,
            month_name VARCHAR(15) NOT NULL,
            year_month_key INT NOT NULL,
            CONSTRAINT PK_dim_date PRIMARY KEY (date_key),
            CONSTRAINT UQ_dim_date_calendar_date UNIQUE (calendar_date),
            CONSTRAINT CK_dim_date_attributes CHECK (
                date_key = YEAR(calendar_date) * 10000 + MONTH(calendar_date) * 100 + DAY(calendar_date)
                AND calendar_year = YEAR(calendar_date)
                AND calendar_quarter = DATEPART(QUARTER, calendar_date)
                AND month_number = MONTH(calendar_date)
                AND day_of_month = DAY(calendar_date)
                AND year_month_key = YEAR(calendar_date) * 100 + MONTH(calendar_date)
            )
        );
        PRINT 'Created dw.dim_date.';
    END
    ELSE
        PRINT 'Retaining dw.dim_date.';

    IF OBJECT_ID(N'dw.dim_customer', N'U') IS NULL
    BEGIN
        CREATE TABLE dw.dim_customer
        (
            customer_key INT IDENTITY(1,1) NOT NULL,
            customer_id VARCHAR(50) NOT NULL,
            customer_unique_id VARCHAR(50) NOT NULL,
            customer_zip_code_prefix INT NULL,
            customer_city VARCHAR(100) NULL,
            customer_state CHAR(2) NULL,
            representative_latitude DECIMAL(10,7) NULL,
            representative_longitude DECIMAL(10,7) NULL,
            CONSTRAINT PK_dim_customer PRIMARY KEY (customer_key),
            CONSTRAINT UQ_dim_customer_customer_id UNIQUE (customer_id)
        );
        PRINT 'Created dw.dim_customer.';
    END
    ELSE
        PRINT 'Retaining dw.dim_customer.';

    IF OBJECT_ID(N'dw.dim_product', N'U') IS NULL
    BEGIN
        CREATE TABLE dw.dim_product
        (
            product_key INT IDENTITY(1,1) NOT NULL,
            product_id VARCHAR(50) NOT NULL,
            product_category_name VARCHAR(100) NULL,
            product_category_name_english VARCHAR(100) NULL,
            product_name_length INT NULL,
            product_description_length INT NULL,
            product_photos_qty INT NULL,
            product_weight_g DECIMAL(12,2) NULL,
            product_length_cm DECIMAL(12,2) NULL,
            product_height_cm DECIMAL(12,2) NULL,
            product_width_cm DECIMAL(12,2) NULL,
            CONSTRAINT PK_dim_product PRIMARY KEY (product_key),
            CONSTRAINT UQ_dim_product_product_id UNIQUE (product_id)
        );
        PRINT 'Created dw.dim_product.';
    END
    ELSE
        PRINT 'Retaining dw.dim_product.';

    IF OBJECT_ID(N'dw.dim_seller', N'U') IS NULL
    BEGIN
        CREATE TABLE dw.dim_seller
        (
            seller_key INT IDENTITY(1,1) NOT NULL,
            seller_id VARCHAR(50) NOT NULL,
            seller_zip_code_prefix INT NULL,
            seller_city VARCHAR(100) NULL,
            seller_state CHAR(2) NULL,
            representative_latitude DECIMAL(10,7) NULL,
            representative_longitude DECIMAL(10,7) NULL,
            CONSTRAINT PK_dim_seller PRIMARY KEY (seller_key),
            CONSTRAINT UQ_dim_seller_seller_id UNIQUE (seller_id)
        );
        PRINT 'Created dw.dim_seller.';
    END
    ELSE
        PRINT 'Retaining dw.dim_seller.';

    IF OBJECT_ID(N'dw.dim_order_status', N'U') IS NULL
    BEGIN
        CREATE TABLE dw.dim_order_status
        (
            order_status_key INT IDENTITY(1,1) NOT NULL,
            order_status VARCHAR(30) NOT NULL,
            CONSTRAINT PK_dim_order_status PRIMARY KEY (order_status_key),
            CONSTRAINT UQ_dim_order_status_order_status UNIQUE (order_status)
        );
        PRINT 'Created dw.dim_order_status.';
    END
    ELSE
        PRINT 'Retaining dw.dim_order_status.';

    IF OBJECT_ID(N'dw.dim_payment_method', N'U') IS NULL
    BEGIN
        CREATE TABLE dw.dim_payment_method
        (
            payment_method_key INT IDENTITY(1,1) NOT NULL,
            payment_type VARCHAR(30) NULL,
            payment_method_label VARCHAR(50) NOT NULL,
            CONSTRAINT PK_dim_payment_method PRIMARY KEY (payment_method_key),
            CONSTRAINT CK_dim_payment_method_unknown CHECK (
                (payment_method_key = 0 AND payment_type IS NULL AND payment_method_label = 'Unknown')
                OR (payment_method_key > 0 AND payment_type IS NOT NULL AND LEN(LTRIM(RTRIM(payment_type))) > 0)
            )
        );
        PRINT 'Created dw.dim_payment_method.';
    END
    ELSE
        PRINT 'Retaining dw.dim_payment_method.';

    -- A filtered index enforces uniqueness of actual source payment types.
    -- The CHECK constraint and primary key reserve exactly one possible key-0 row.
    IF NOT EXISTS (SELECT 1 FROM sys.indexes
                   WHERE object_id = OBJECT_ID(N'dw.dim_payment_method')
                     AND name = N'UX_dim_payment_method_payment_type')
        CREATE UNIQUE INDEX UX_dim_payment_method_payment_type
            ON dw.dim_payment_method(payment_type) WHERE payment_type IS NOT NULL;

    -- Nonunique access path for repeat-customer analysis; stable identity is not unique.
    IF NOT EXISTS (SELECT 1 FROM sys.indexes
                   WHERE object_id = OBJECT_ID(N'dw.dim_customer')
                     AND name = N'IX_dim_customer_customer_unique_id')
        CREATE INDEX IX_dim_customer_customer_unique_id
            ON dw.dim_customer(customer_unique_id);

    -- Validate exact column names, types, nullability and identity flags.
    DECLARE @expected TABLE (
        table_name SYSNAME, column_name SYSNAME, type_spec VARCHAR(40),
        is_nullable BIT, is_identity BIT,
        PRIMARY KEY (table_name, column_name)
    );
    INSERT INTO @expected VALUES
        ('dim_date', 'date_key', 'int', 0, 0),
        ('dim_date', 'calendar_date', 'date', 0, 0),
        ('dim_date', 'calendar_year', 'smallint', 0, 0),
        ('dim_date', 'calendar_quarter', 'tinyint', 0, 0),
        ('dim_date', 'month_number', 'tinyint', 0, 0),
        ('dim_date', 'day_of_month', 'tinyint', 0, 0),
        ('dim_date', 'month_name', 'varchar(15)', 0, 0),
        ('dim_date', 'year_month_key', 'int', 0, 0),
        ('dim_customer', 'customer_key', 'int', 0, 1),
        ('dim_customer', 'customer_id', 'varchar(50)', 0, 0),
        ('dim_customer', 'customer_unique_id', 'varchar(50)', 0, 0),
        ('dim_customer', 'customer_zip_code_prefix', 'int', 1, 0),
        ('dim_customer', 'customer_city', 'varchar(100)', 1, 0),
        ('dim_customer', 'customer_state', 'char(2)', 1, 0),
        ('dim_customer', 'representative_latitude', 'decimal(10,7)', 1, 0),
        ('dim_customer', 'representative_longitude', 'decimal(10,7)', 1, 0),
        ('dim_product', 'product_key', 'int', 0, 1),
        ('dim_product', 'product_id', 'varchar(50)', 0, 0),
        ('dim_product', 'product_category_name', 'varchar(100)', 1, 0),
        ('dim_product', 'product_category_name_english', 'varchar(100)', 1, 0),
        ('dim_product', 'product_name_length', 'int', 1, 0),
        ('dim_product', 'product_description_length', 'int', 1, 0),
        ('dim_product', 'product_photos_qty', 'int', 1, 0),
        ('dim_product', 'product_weight_g', 'decimal(12,2)', 1, 0),
        ('dim_product', 'product_length_cm', 'decimal(12,2)', 1, 0),
        ('dim_product', 'product_height_cm', 'decimal(12,2)', 1, 0),
        ('dim_product', 'product_width_cm', 'decimal(12,2)', 1, 0),
        ('dim_seller', 'seller_key', 'int', 0, 1),
        ('dim_seller', 'seller_id', 'varchar(50)', 0, 0),
        ('dim_seller', 'seller_zip_code_prefix', 'int', 1, 0),
        ('dim_seller', 'seller_city', 'varchar(100)', 1, 0),
        ('dim_seller', 'seller_state', 'char(2)', 1, 0),
        ('dim_seller', 'representative_latitude', 'decimal(10,7)', 1, 0),
        ('dim_seller', 'representative_longitude', 'decimal(10,7)', 1, 0),
        ('dim_order_status', 'order_status_key', 'int', 0, 1),
        ('dim_order_status', 'order_status', 'varchar(30)', 0, 0),
        ('dim_payment_method', 'payment_method_key', 'int', 0, 1),
        ('dim_payment_method', 'payment_type', 'varchar(30)', 1, 0),
        ('dim_payment_method', 'payment_method_label', 'varchar(50)', 0, 0);

    DECLARE @actual TABLE (
        table_name SYSNAME, column_name SYSNAME, type_spec VARCHAR(40),
        is_nullable BIT, is_identity BIT,
        PRIMARY KEY (table_name, column_name)
    );
    INSERT INTO @actual
    SELECT t.name, c.name,
        CASE WHEN ty.name IN ('varchar', 'char')
            THEN CONCAT(ty.name, '(', c.max_length, ')')
             WHEN ty.name IN ('decimal', 'numeric')
            THEN CONCAT(ty.name, '(', c.precision, ',', c.scale, ')')
             ELSE ty.name END,
        c.is_nullable, c.is_identity
    FROM sys.tables t
    JOIN sys.schemas s ON s.schema_id = t.schema_id
    JOIN sys.columns c ON c.object_id = t.object_id
    JOIN sys.types ty ON ty.user_type_id = c.user_type_id
    WHERE s.name = N'dw' AND t.name IN (SELECT table_name FROM @expected);

    DECLARE @differences INT;
    SELECT @differences = COUNT(*) FROM (
        SELECT * FROM @expected EXCEPT SELECT * FROM @actual
    ) missing_or_changed;
    SELECT @differences = @differences + COUNT(*) FROM (
        SELECT * FROM @actual EXCEPT SELECT * FROM @expected
    ) unexpected_or_changed;

    IF @differences <> 0
    BEGIN
        SELECT 'Expected but not found' AS discrepancy, * FROM (
            SELECT * FROM @expected EXCEPT SELECT * FROM @actual
        ) d;
        SELECT 'Unexpected actual' AS discrepancy, * FROM (
            SELECT * FROM @actual EXCEPT SELECT * FROM @expected
        ) d;
        THROW 51022, 'Dimension column contract mismatch; inspect differences.', 1;
    END;

    -- Validate expected primary and natural-key uniqueness constraints by column.
    DECLARE @keys TABLE (table_name SYSNAME, column_name SYSNAME, key_type CHAR(2));
    INSERT INTO @keys VALUES
        ('dim_date', 'date_key', 'PK'),
        ('dim_customer', 'customer_key', 'PK'),
        ('dim_product', 'product_key', 'PK'),
        ('dim_seller', 'seller_key', 'PK'),
        ('dim_order_status', 'order_status_key', 'PK'),
        ('dim_payment_method', 'payment_method_key', 'PK'),
        ('dim_date', 'calendar_date', 'UQ'),
        ('dim_customer', 'customer_id', 'UQ'),
        ('dim_product', 'product_id', 'UQ'),
        ('dim_seller', 'seller_id', 'UQ'),
        ('dim_order_status', 'order_status', 'UQ');

    IF EXISTS (
        SELECT 1 FROM @keys k WHERE NOT EXISTS (
            SELECT 1 FROM sys.key_constraints kc
            JOIN sys.tables t ON t.object_id = kc.parent_object_id
            JOIN sys.indexes i ON i.object_id = t.object_id AND i.index_id = kc.unique_index_id
            JOIN sys.index_columns ic ON ic.object_id = i.object_id AND ic.index_id = i.index_id
            JOIN sys.columns c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
            WHERE t.schema_id = SCHEMA_ID(N'dw') AND t.name = k.table_name
              AND kc.type COLLATE DATABASE_DEFAULT = k.key_type AND c.name = k.column_name
              AND i.is_disabled = 0 AND ic.key_ordinal = 1
              AND NOT EXISTS (SELECT 1 FROM sys.index_columns more
                  WHERE more.object_id = i.object_id AND more.index_id = i.index_id
                    AND more.key_ordinal > 1)
        )
    ) THROW 51023, 'Required dimension primary or natural key constraint is missing.', 1;

    IF NOT EXISTS (
        SELECT 1 FROM sys.indexes i
        JOIN sys.index_columns ic ON ic.object_id=i.object_id AND ic.index_id=i.index_id
        JOIN sys.columns c ON c.object_id=ic.object_id AND c.column_id=ic.column_id
        WHERE i.object_id = OBJECT_ID(N'dw.dim_payment_method')
          AND i.name = N'UX_dim_payment_method_payment_type'
          AND i.is_unique=1 AND i.is_disabled=0 AND i.has_filter=1
          AND c.name=N'payment_type' AND ic.key_ordinal=1
          AND NOT EXISTS (SELECT 1 FROM sys.index_columns more
              WHERE more.object_id=i.object_id AND more.index_id=i.index_id AND more.key_ordinal>1)
          AND LOWER(REPLACE(REPLACE(REPLACE(REPLACE(REPLACE(i.filter_definition,'[',''),']',''),'(',''),')',''),' ',''))
              = 'payment_typeisnotnull'
    ) THROW 51024, 'Required filtered unique payment index is missing or incorrect.', 1;

    IF (SELECT COUNT(*) FROM sys.check_constraints
        WHERE is_disabled=0 AND is_not_trusted=0 AND (
            (parent_object_id=OBJECT_ID(N'dw.dim_date') AND name=N'CK_dim_date_attributes')
            OR (parent_object_id=OBJECT_ID(N'dw.dim_payment_method') AND name=N'CK_dim_payment_method_unknown')
        )) <> 2
        THROW 51025, 'Required dimension CHECK constraints are missing or untrusted.', 1;

    COMMIT TRANSACTION;

    SELECT (SELECT COUNT(DISTINCT table_name) FROM @actual) AS DimensionTables,
           (SELECT COUNT(*) FROM @expected) AS ExpectedColumns,
           (SELECT COUNT(*) FROM @actual) AS ActualColumns,
           @differences AS MetadataDifferences;
    SELECT (SELECT COUNT(*) FROM @actual WHERE is_identity=1) AS IdentityColumns,
           (SELECT COUNT(*) FROM @keys WHERE key_type='PK') AS VerifiedPrimaryKeys,
           (SELECT COUNT(*) FROM @keys WHERE key_type='UQ') AS VerifiedNaturalKeyConstraints,
           1 AS VerifiedFilteredUniqueIndex;
    PRINT 'PASS: Six dimension tables, 39 columns and required key structures verified.';
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;
GO
