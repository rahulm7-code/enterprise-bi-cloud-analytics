/*
Project 4 - Enterprise Business Intelligence & Cloud Analytics
Step 3.4: Create the three dimensional fact tables.
References: docs/source_to_target_mapping.md, docs/dimensional_model.md.
Requirements: FR-03, FR-04, FR-10, NFR-01, NFR-05, NFR-07.
Run in OlistEnterpriseDW using sqlcmd -b. No source writes or data loads.
Existing tables are retained; contract mismatches fail rather than rebuild.
*/
SET NOCOUNT ON;
SET XACT_ABORT ON;

IF DB_NAME() <> N'OlistEnterpriseDW'
    THROW 51100, 'Incorrect database context. Fact setup stopped.', 1;

IF SCHEMA_ID(N'dw') IS NULL
    THROW 51101, 'Missing dw schema. Run warehouse initialization first.', 1;

IF OBJECT_ID(N'dw.dim_date', N'U') IS NULL
   OR OBJECT_ID(N'dw.dim_customer', N'U') IS NULL
   OR OBJECT_ID(N'dw.dim_product', N'U') IS NULL
   OR OBJECT_ID(N'dw.dim_seller', N'U') IS NULL
   OR OBJECT_ID(N'dw.dim_order_status', N'U') IS NULL
   OR OBJECT_ID(N'dw.dim_payment_method', N'U') IS NULL
    THROW 51102, 'Missing dimension tables. Run dimension creation first.', 1;

BEGIN TRY
    BEGIN TRANSACTION;

    IF OBJECT_ID(N'dw.fact_order', N'U') IS NULL
    BEGIN
        CREATE TABLE dw.fact_order
        (
            order_id                            VARCHAR(50)      NOT NULL,
            customer_key                        INT              NOT NULL,
            purchase_date_key                   INT              NOT NULL,
            order_status_key                    INT              NOT NULL,
            order_purchase_timestamp            DATETIME2(0)     NOT NULL,
            order_approved_at                   DATETIME2(0)     NULL,
            order_delivered_carrier_date        DATETIME2(0)     NULL,
            order_delivered_customer_date       DATETIME2(0)     NULL,
            order_estimated_delivery_date       DATETIME2(0)     NOT NULL,
            delivery_days                       INT              NULL,
            days_vs_estimate                    INT              NULL,
            on_time_flag                        BIT              NULL,
            delivery_segment                    VARCHAR(20)      NULL,
            latest_review_id                    VARCHAR(50)      NULL,
            latest_review_score                 TINYINT          NULL,
            latest_review_creation_date         DATETIME2(0)     NULL,
            latest_review_answer_timestamp      DATETIME2(0)     NULL,
            any_shipping_limit_breach           BIT              NULL,
            CONSTRAINT PK_fact_order PRIMARY KEY (order_id),
            CONSTRAINT FK_fact_order_customer
                FOREIGN KEY (customer_key) REFERENCES dw.dim_customer(customer_key),
            CONSTRAINT FK_fact_order_date
                FOREIGN KEY (purchase_date_key) REFERENCES dw.dim_date(date_key),
            CONSTRAINT FK_fact_order_order_status
                FOREIGN KEY (order_status_key) REFERENCES dw.dim_order_status(order_status_key),
            CONSTRAINT CK_fact_order_review_score
                CHECK (latest_review_score BETWEEN 1 AND 5)
        );
        PRINT 'Created dw.fact_order.';
    END
    ELSE PRINT 'Retained dw.fact_order.';

    IF OBJECT_ID(N'dw.fact_order_item', N'U') IS NULL
    BEGIN
        CREATE TABLE dw.fact_order_item
        (
            order_id                            VARCHAR(50)      NOT NULL,
            customer_key                        INT              NOT NULL,
            purchase_date_key                   INT              NOT NULL,
            order_status_key                    INT              NOT NULL,
            order_item_id                       INT              NOT NULL,
            product_key                         INT              NOT NULL,
            seller_key                          INT              NOT NULL,
            shipping_limit_date                 DATETIME2(0)     NOT NULL,
            price                               DECIMAL(12,2)    NOT NULL,
            freight_value                       DECIMAL(12,2)    NOT NULL,
            shipping_limit_breach_flag          BIT              NULL,
            CONSTRAINT PK_fact_order_item PRIMARY KEY (order_id, order_item_id),
            CONSTRAINT FK_fact_order_item_customer
                FOREIGN KEY (customer_key) REFERENCES dw.dim_customer(customer_key),
            CONSTRAINT FK_fact_order_item_date
                FOREIGN KEY (purchase_date_key) REFERENCES dw.dim_date(date_key),
            CONSTRAINT FK_fact_order_item_order_status
                FOREIGN KEY (order_status_key) REFERENCES dw.dim_order_status(order_status_key),
            CONSTRAINT FK_fact_order_item_product
                FOREIGN KEY (product_key) REFERENCES dw.dim_product(product_key),
            CONSTRAINT FK_fact_order_item_seller
                FOREIGN KEY (seller_key) REFERENCES dw.dim_seller(seller_key)
        );
        PRINT 'Created dw.fact_order_item.';
    END
    ELSE PRINT 'Retained dw.fact_order_item.';

    IF OBJECT_ID(N'dw.fact_payment', N'U') IS NULL
    BEGIN
        CREATE TABLE dw.fact_payment
        (
            order_id                            VARCHAR(50)      NOT NULL,
            customer_key                        INT              NOT NULL,
            purchase_date_key                   INT              NOT NULL,
            order_status_key                    INT              NOT NULL,
            payment_sequential                  INT              NOT NULL,
            payment_method_key                  INT              NOT NULL,
            payment_installments                INT              NULL,
            payment_value                       DECIMAL(12,2)    NULL,
            CONSTRAINT PK_fact_payment PRIMARY KEY (order_id, payment_sequential),
            CONSTRAINT FK_fact_payment_customer
                FOREIGN KEY (customer_key) REFERENCES dw.dim_customer(customer_key),
            CONSTRAINT FK_fact_payment_date
                FOREIGN KEY (purchase_date_key) REFERENCES dw.dim_date(date_key),
            CONSTRAINT FK_fact_payment_order_status
                FOREIGN KEY (order_status_key) REFERENCES dw.dim_order_status(order_status_key),
            CONSTRAINT FK_fact_payment_payment_method
                FOREIGN KEY (payment_method_key) REFERENCES dw.dim_payment_method(payment_method_key)
        );
        PRINT 'Created dw.fact_payment.';
    END
    ELSE PRINT 'Retained dw.fact_payment.';

    -- Compare the complete column contract, including nullability and precision.
    -- Explicit database collation avoids conflicts with catalog text columns.
    DECLARE @ExpectedColumns TABLE
    (
        object_id INT NOT NULL,
        column_name SYSNAME NOT NULL,
        type_id INT NOT NULL,
        max_length SMALLINT NULL,
        numeric_precision TINYINT NULL,
        numeric_scale TINYINT NULL,
        is_nullable BIT NOT NULL,
        PRIMARY KEY (object_id, column_name)
    );
    INSERT INTO @ExpectedColumns VALUES
        (OBJECT_ID(N'dw.fact_order'), N'order_id', TYPE_ID(N'varchar'), 50, NULL, NULL, 0),
        (OBJECT_ID(N'dw.fact_order'), N'customer_key', TYPE_ID(N'int'), NULL, NULL, NULL, 0),
        (OBJECT_ID(N'dw.fact_order'), N'purchase_date_key', TYPE_ID(N'int'), NULL, NULL, NULL, 0),
        (OBJECT_ID(N'dw.fact_order'), N'order_status_key', TYPE_ID(N'int'), NULL, NULL, NULL, 0),
        (OBJECT_ID(N'dw.fact_order'), N'order_purchase_timestamp', TYPE_ID(N'datetime2'), NULL, NULL, 0, 0),
        (OBJECT_ID(N'dw.fact_order'), N'order_approved_at', TYPE_ID(N'datetime2'), NULL, NULL, 0, 1),
        (OBJECT_ID(N'dw.fact_order'), N'order_delivered_carrier_date', TYPE_ID(N'datetime2'), NULL, NULL, 0, 1),
        (OBJECT_ID(N'dw.fact_order'), N'order_delivered_customer_date', TYPE_ID(N'datetime2'), NULL, NULL, 0, 1),
        (OBJECT_ID(N'dw.fact_order'), N'order_estimated_delivery_date', TYPE_ID(N'datetime2'), NULL, NULL, 0, 0),
        (OBJECT_ID(N'dw.fact_order'), N'delivery_days', TYPE_ID(N'int'), NULL, NULL, NULL, 1),
        (OBJECT_ID(N'dw.fact_order'), N'days_vs_estimate', TYPE_ID(N'int'), NULL, NULL, NULL, 1),
        (OBJECT_ID(N'dw.fact_order'), N'on_time_flag', TYPE_ID(N'bit'), NULL, NULL, NULL, 1),
        (OBJECT_ID(N'dw.fact_order'), N'delivery_segment', TYPE_ID(N'varchar'), 20, NULL, NULL, 1),
        (OBJECT_ID(N'dw.fact_order'), N'latest_review_id', TYPE_ID(N'varchar'), 50, NULL, NULL, 1),
        (OBJECT_ID(N'dw.fact_order'), N'latest_review_score', TYPE_ID(N'tinyint'), NULL, NULL, NULL, 1),
        (OBJECT_ID(N'dw.fact_order'), N'latest_review_creation_date', TYPE_ID(N'datetime2'), NULL, NULL, 0, 1),
        (OBJECT_ID(N'dw.fact_order'), N'latest_review_answer_timestamp', TYPE_ID(N'datetime2'), NULL, NULL, 0, 1),
        (OBJECT_ID(N'dw.fact_order'), N'any_shipping_limit_breach', TYPE_ID(N'bit'), NULL, NULL, NULL, 1),
        (OBJECT_ID(N'dw.fact_order_item'), N'order_id', TYPE_ID(N'varchar'), 50, NULL, NULL, 0),
        (OBJECT_ID(N'dw.fact_order_item'), N'customer_key', TYPE_ID(N'int'), NULL, NULL, NULL, 0),
        (OBJECT_ID(N'dw.fact_order_item'), N'purchase_date_key', TYPE_ID(N'int'), NULL, NULL, NULL, 0),
        (OBJECT_ID(N'dw.fact_order_item'), N'order_status_key', TYPE_ID(N'int'), NULL, NULL, NULL, 0),
        (OBJECT_ID(N'dw.fact_order_item'), N'order_item_id', TYPE_ID(N'int'), NULL, NULL, NULL, 0),
        (OBJECT_ID(N'dw.fact_order_item'), N'product_key', TYPE_ID(N'int'), NULL, NULL, NULL, 0),
        (OBJECT_ID(N'dw.fact_order_item'), N'seller_key', TYPE_ID(N'int'), NULL, NULL, NULL, 0),
        (OBJECT_ID(N'dw.fact_order_item'), N'shipping_limit_date', TYPE_ID(N'datetime2'), NULL, NULL, 0, 0),
        (OBJECT_ID(N'dw.fact_order_item'), N'price', TYPE_ID(N'decimal'), NULL, 12, 2, 0),
        (OBJECT_ID(N'dw.fact_order_item'), N'freight_value', TYPE_ID(N'decimal'), NULL, 12, 2, 0),
        (OBJECT_ID(N'dw.fact_order_item'), N'shipping_limit_breach_flag', TYPE_ID(N'bit'), NULL, NULL, NULL, 1),
        (OBJECT_ID(N'dw.fact_payment'), N'order_id', TYPE_ID(N'varchar'), 50, NULL, NULL, 0),
        (OBJECT_ID(N'dw.fact_payment'), N'customer_key', TYPE_ID(N'int'), NULL, NULL, NULL, 0),
        (OBJECT_ID(N'dw.fact_payment'), N'purchase_date_key', TYPE_ID(N'int'), NULL, NULL, NULL, 0),
        (OBJECT_ID(N'dw.fact_payment'), N'order_status_key', TYPE_ID(N'int'), NULL, NULL, NULL, 0),
        (OBJECT_ID(N'dw.fact_payment'), N'payment_sequential', TYPE_ID(N'int'), NULL, NULL, NULL, 0),
        (OBJECT_ID(N'dw.fact_payment'), N'payment_method_key', TYPE_ID(N'int'), NULL, NULL, NULL, 0),
        (OBJECT_ID(N'dw.fact_payment'), N'payment_installments', TYPE_ID(N'int'), NULL, NULL, NULL, 1),
        (OBJECT_ID(N'dw.fact_payment'), N'payment_value', TYPE_ID(N'decimal'), NULL, 12, 2, 1);

    DECLARE @ExpectedCount INT = (SELECT COUNT(*) FROM @ExpectedColumns);
    DECLARE @ActualCount INT, @MetadataDifferences INT, @IdentityColumns INT;
    DECLARE @FactTables INT;

    SELECT @FactTables = COUNT(*) FROM sys.tables
    WHERE object_id IN (OBJECT_ID(N'dw.fact_order'), OBJECT_ID(N'dw.fact_order_item'), OBJECT_ID(N'dw.fact_payment'));

    SELECT @ActualCount = COUNT(*), @IdentityColumns = SUM(CONVERT(INT, c.is_identity))
    FROM sys.columns AS c
    WHERE c.object_id IN (SELECT object_id FROM @ExpectedColumns);

    SELECT @MetadataDifferences = COUNT(*)
    FROM @ExpectedColumns AS e
    LEFT JOIN sys.columns AS c
      ON c.object_id = e.object_id
     AND c.name COLLATE DATABASE_DEFAULT = e.column_name COLLATE DATABASE_DEFAULT
    WHERE c.column_id IS NULL
       OR c.user_type_id <> e.type_id
       OR (e.max_length IS NOT NULL AND c.max_length <> e.max_length)
       OR (e.numeric_precision IS NOT NULL AND c.precision <> e.numeric_precision)
       OR (e.numeric_scale IS NOT NULL AND c.scale <> e.numeric_scale)
       OR c.is_nullable <> e.is_nullable
       OR c.is_computed <> 0;

    SELECT @FactTables AS FactTables, @ExpectedCount AS ExpectedColumns,
           @ActualCount AS ActualColumns, @MetadataDifferences AS MetadataDifferences,
           @IdentityColumns AS IdentityColumns;

    IF @FactTables <> 3 OR @ExpectedCount <> 37 OR @ActualCount <> 37
       OR @MetadataDifferences <> 0 OR @IdentityColumns <> 0
        THROW 51103, 'Fact column contract mismatch.', 1;

    -- Validate exact primary key columns, including composite key order.
    DECLARE @ExpectedPK TABLE (object_id INT, column_id INT, key_ordinal INT);
    INSERT INTO @ExpectedPK VALUES
        (OBJECT_ID(N'dw.fact_order'), COLUMNPROPERTY(OBJECT_ID(N'dw.fact_order'), N'order_id', 'ColumnId'), 1),
        (OBJECT_ID(N'dw.fact_order_item'), COLUMNPROPERTY(OBJECT_ID(N'dw.fact_order_item'), N'order_id', 'ColumnId'), 1),
        (OBJECT_ID(N'dw.fact_order_item'), COLUMNPROPERTY(OBJECT_ID(N'dw.fact_order_item'), N'order_item_id', 'ColumnId'), 2),
        (OBJECT_ID(N'dw.fact_payment'), COLUMNPROPERTY(OBJECT_ID(N'dw.fact_payment'), N'order_id', 'ColumnId'), 1),
        (OBJECT_ID(N'dw.fact_payment'), COLUMNPROPERTY(OBJECT_ID(N'dw.fact_payment'), N'payment_sequential', 'ColumnId'), 2);

    DECLARE @ActualPK TABLE (object_id INT, column_id INT, key_ordinal INT);
    INSERT INTO @ActualPK
    SELECT i.object_id, ic.column_id, ic.key_ordinal
    FROM sys.indexes AS i
    JOIN sys.index_columns AS ic
      ON ic.object_id = i.object_id AND ic.index_id = i.index_id
    WHERE i.is_primary_key = 1 AND i.is_disabled = 0
      AND ic.key_ordinal > 0
      AND i.object_id IN (SELECT object_id FROM @ExpectedColumns);

    IF EXISTS (SELECT object_id, column_id, key_ordinal FROM @ExpectedPK
               EXCEPT SELECT object_id, column_id, key_ordinal FROM @ActualPK)
       OR EXISTS (SELECT object_id, column_id, key_ordinal FROM @ActualPK
                  EXCEPT SELECT object_id, column_id, key_ordinal FROM @ExpectedPK)
        THROW 51104, 'Fact primary key contract mismatch.', 1;

    -- Validate exact FK column pairs; all must be enabled, trusted and non-cascading.
    -- Numeric catalog identifiers avoid the previous constraint-type collation conflict.
    DECLARE @ExpectedFK TABLE
    (parent_object_id INT, parent_column_id INT, referenced_object_id INT, referenced_column_id INT);
    INSERT INTO @ExpectedFK VALUES
        (OBJECT_ID(N'dw.fact_order'), COLUMNPROPERTY(OBJECT_ID(N'dw.fact_order'), N'customer_key', 'ColumnId'),
         OBJECT_ID(N'dw.dim_customer'), COLUMNPROPERTY(OBJECT_ID(N'dw.dim_customer'), N'customer_key', 'ColumnId')),
        (OBJECT_ID(N'dw.fact_order'), COLUMNPROPERTY(OBJECT_ID(N'dw.fact_order'), N'purchase_date_key', 'ColumnId'),
         OBJECT_ID(N'dw.dim_date'), COLUMNPROPERTY(OBJECT_ID(N'dw.dim_date'), N'date_key', 'ColumnId')),
        (OBJECT_ID(N'dw.fact_order'), COLUMNPROPERTY(OBJECT_ID(N'dw.fact_order'), N'order_status_key', 'ColumnId'),
         OBJECT_ID(N'dw.dim_order_status'), COLUMNPROPERTY(OBJECT_ID(N'dw.dim_order_status'), N'order_status_key', 'ColumnId')),
        (OBJECT_ID(N'dw.fact_order_item'), COLUMNPROPERTY(OBJECT_ID(N'dw.fact_order_item'), N'customer_key', 'ColumnId'),
         OBJECT_ID(N'dw.dim_customer'), COLUMNPROPERTY(OBJECT_ID(N'dw.dim_customer'), N'customer_key', 'ColumnId')),
        (OBJECT_ID(N'dw.fact_order_item'), COLUMNPROPERTY(OBJECT_ID(N'dw.fact_order_item'), N'purchase_date_key', 'ColumnId'),
         OBJECT_ID(N'dw.dim_date'), COLUMNPROPERTY(OBJECT_ID(N'dw.dim_date'), N'date_key', 'ColumnId')),
        (OBJECT_ID(N'dw.fact_order_item'), COLUMNPROPERTY(OBJECT_ID(N'dw.fact_order_item'), N'order_status_key', 'ColumnId'),
         OBJECT_ID(N'dw.dim_order_status'), COLUMNPROPERTY(OBJECT_ID(N'dw.dim_order_status'), N'order_status_key', 'ColumnId')),
        (OBJECT_ID(N'dw.fact_order_item'), COLUMNPROPERTY(OBJECT_ID(N'dw.fact_order_item'), N'product_key', 'ColumnId'),
         OBJECT_ID(N'dw.dim_product'), COLUMNPROPERTY(OBJECT_ID(N'dw.dim_product'), N'product_key', 'ColumnId')),
        (OBJECT_ID(N'dw.fact_order_item'), COLUMNPROPERTY(OBJECT_ID(N'dw.fact_order_item'), N'seller_key', 'ColumnId'),
         OBJECT_ID(N'dw.dim_seller'), COLUMNPROPERTY(OBJECT_ID(N'dw.dim_seller'), N'seller_key', 'ColumnId')),
        (OBJECT_ID(N'dw.fact_payment'), COLUMNPROPERTY(OBJECT_ID(N'dw.fact_payment'), N'customer_key', 'ColumnId'),
         OBJECT_ID(N'dw.dim_customer'), COLUMNPROPERTY(OBJECT_ID(N'dw.dim_customer'), N'customer_key', 'ColumnId')),
        (OBJECT_ID(N'dw.fact_payment'), COLUMNPROPERTY(OBJECT_ID(N'dw.fact_payment'), N'purchase_date_key', 'ColumnId'),
         OBJECT_ID(N'dw.dim_date'), COLUMNPROPERTY(OBJECT_ID(N'dw.dim_date'), N'date_key', 'ColumnId')),
        (OBJECT_ID(N'dw.fact_payment'), COLUMNPROPERTY(OBJECT_ID(N'dw.fact_payment'), N'order_status_key', 'ColumnId'),
         OBJECT_ID(N'dw.dim_order_status'), COLUMNPROPERTY(OBJECT_ID(N'dw.dim_order_status'), N'order_status_key', 'ColumnId')),
        (OBJECT_ID(N'dw.fact_payment'), COLUMNPROPERTY(OBJECT_ID(N'dw.fact_payment'), N'payment_method_key', 'ColumnId'),
         OBJECT_ID(N'dw.dim_payment_method'), COLUMNPROPERTY(OBJECT_ID(N'dw.dim_payment_method'), N'payment_method_key', 'ColumnId'));

    DECLARE @ActualFK TABLE
    (parent_object_id INT, parent_column_id INT, referenced_object_id INT, referenced_column_id INT);
    INSERT INTO @ActualFK
    SELECT fkc.parent_object_id, fkc.parent_column_id,
           fkc.referenced_object_id, fkc.referenced_column_id
    FROM sys.foreign_keys AS fk
    JOIN sys.foreign_key_columns AS fkc ON fkc.constraint_object_id = fk.object_id
    WHERE fk.parent_object_id IN (SELECT object_id FROM @ExpectedColumns)
      AND fk.is_disabled = 0 AND fk.is_not_trusted = 0
      AND fk.delete_referential_action = 0 AND fk.update_referential_action = 0
      AND (SELECT COUNT(*) FROM sys.foreign_key_columns AS x
           WHERE x.constraint_object_id = fk.object_id) = 1;

    DECLARE @FKCount INT = (SELECT COUNT(*) FROM sys.foreign_keys
        WHERE parent_object_id IN (SELECT object_id FROM @ExpectedColumns));
    DECLARE @VerifiedFKCount INT = (SELECT COUNT(*) FROM @ActualFK);
    DECLARE @PKCount INT = (SELECT COUNT(DISTINCT object_id) FROM @ActualPK);
    DECLARE @ReviewCheckCount INT = (SELECT COUNT(*) FROM sys.check_constraints
        WHERE parent_object_id = OBJECT_ID(N'dw.fact_order')
          AND name COLLATE DATABASE_DEFAULT = N'CK_fact_order_review_score' COLLATE DATABASE_DEFAULT
          AND is_disabled = 0 AND is_not_trusted = 0);

    SELECT @PKCount AS VerifiedPrimaryKeys, @FKCount AS ForeignKeys,
           @VerifiedFKCount AS VerifiedForeignKeys, @ReviewCheckCount AS EnabledReviewScoreCheck;

    IF @PKCount <> 3 OR @FKCount <> 12 OR @VerifiedFKCount <> 12
       OR @ReviewCheckCount <> 1
       OR EXISTS (SELECT * FROM @ExpectedFK EXCEPT SELECT * FROM @ActualFK)
       OR EXISTS (SELECT * FROM @ActualFK EXCEPT SELECT * FROM @ExpectedFK)
        THROW 51105, 'Fact foreign key or review-check contract mismatch.', 1;

    COMMIT TRANSACTION;
    PRINT 'PASS: Three fact tables, 37 columns and 12 dimension relationships verified.';
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;
GO
