/* Project 4 - Step 3.7: pre-ETL physical warehouse acceptance.
   Execute only against OlistEnterpriseDW after scripts 01-06.
   Synthetic behavior tests are rolled back; IDENTITY counters may advance.
   Never execute against the original source database. */
SET QUOTED_IDENTIFIER ON;
SET ANSI_NULLS ON;
SET ANSI_PADDING ON;
SET ANSI_WARNINGS ON;
SET ARITHABORT ON;
SET CONCAT_NULL_YIELDS_NULL ON;
SET NUMERIC_ROUNDABORT OFF;
GO
SET NOCOUNT ON;
SET XACT_ABORT ON;
IF DB_NAME() <> N'OlistEnterpriseDW'
    THROW 51200, 'Incorrect database context.', 1;
IF @@TRANCOUNT <> 0
    THROW 51201, 'Run in a fresh session without an open transaction.', 1;

DECLARE @expected TABLE (schema_name SYSNAME, table_name SYSNAME, column_count INT, expected_rows BIGINT);
INSERT @expected VALUES
    (N'stg', N'customers', 5, 0),
    (N'stg', N'orders', 8, 0),
    (N'stg', N'order_items', 7, 0),
    (N'stg', N'order_payments', 5, 0),
    (N'stg', N'order_reviews', 8, 0),
    (N'stg', N'products', 9, 0),
    (N'stg', N'sellers', 4, 0),
    (N'stg', N'geolocation_zip', 6, 0),
    (N'stg', N'product_category_translation', 2, 0),
    (N'dw', N'dim_date', 8, 1827),
    (N'dw', N'dim_customer', 8, 0),
    (N'dw', N'dim_product', 11, 0),
    (N'dw', N'dim_seller', 7, 0),
    (N'dw', N'dim_order_status', 2, 0),
    (N'dw', N'dim_payment_method', 3, 1),
    (N'dw', N'fact_order', 18, 0),
    (N'dw', N'fact_order_item', 11, 0),
    (N'dw', N'fact_payment', 8, 0),
    (N'audit', N'etl_run', 8, 0),
    (N'audit', N'etl_task', 11, 0),
    (N'dq', N'data_quality_issue', 9, 0),
    (N'dq', N'reconciliation_result', 10, 0);
DECLARE @actual TABLE (schema_name SYSNAME, table_name SYSNAME, column_count INT);
INSERT @actual
SELECT s.name, t.name, COUNT(c.column_id)
FROM sys.tables AS t JOIN sys.schemas AS s ON t.schema_id=s.schema_id
JOIN sys.columns AS c ON c.object_id=t.object_id
WHERE s.name IN (N'stg',N'dw',N'audit',N'dq')
GROUP BY s.name,t.name;
IF EXISTS (SELECT schema_name,table_name,column_count FROM @expected EXCEPT SELECT * FROM @actual)
 OR EXISTS (SELECT * FROM @actual EXCEPT SELECT schema_name,table_name,column_count FROM @expected)
    THROW 51202, 'Warehouse table/column inventory differs from contract.', 1;
SELECT schema_name AS SchemaName, COUNT(*) AS Tables, SUM(column_count) AS Columns
FROM @actual GROUP BY schema_name ORDER BY schema_name;
SELECT COUNT(*) AS WarehouseTables, SUM(column_count) AS WarehouseColumns FROM @actual;

DECLARE @pk INT, @fk INT, @trusted_fk INT, @trusted_checks INT;
SELECT @pk=COUNT(*) FROM sys.key_constraints k JOIN sys.tables t ON t.object_id=k.parent_object_id
WHERE k.type=N'PK' AND SCHEMA_NAME(t.schema_id) IN (N'stg',N'dw',N'audit',N'dq');
SELECT @fk=COUNT(*), @trusted_fk=SUM(CASE WHEN f.is_disabled=0 AND f.is_not_trusted=0 AND f.delete_referential_action=0 AND f.update_referential_action=0 THEN 1 ELSE 0 END)
FROM sys.foreign_keys f JOIN sys.tables t ON t.object_id=f.parent_object_id
WHERE SCHEMA_NAME(t.schema_id) IN (N'stg',N'dw',N'audit',N'dq');
SELECT @trusted_checks=COUNT(*) FROM sys.check_constraints c JOIN sys.tables t ON t.object_id=c.parent_object_id
WHERE SCHEMA_NAME(t.schema_id) IN (N'stg',N'dw',N'audit',N'dq') AND c.is_disabled=0 AND c.is_not_trusted=0;
IF @pk<>13 OR @fk<>15 OR ISNULL(@trusted_fk,0)<>15 OR @trusted_checks<>11
    THROW 51203, 'Unexpected primary key, foreign key or trusted check inventory.', 1;
IF (SELECT COUNT(*) FROM sys.check_constraints c JOIN sys.tables t ON t.object_id=c.parent_object_id
    WHERE SCHEMA_NAME(t.schema_id) IN (N'stg',N'dw',N'audit',N'dq'))<>11
    THROW 51204, 'Unexpected check constraint inventory.', 1;
SELECT @pk AS PrimaryKeys,@fk AS ForeignKeys,@trusted_fk AS TrustedNonCascadingFKs,@trusted_checks AS TrustedChecks;

-- Exact counts: deliberately scoped to a warehouse not yet loaded by ETL.
DECLARE @counts TABLE (schema_name SYSNAME, table_name SYSNAME, actual_rows BIGINT);
INSERT @counts SELECT N'stg', N'customers', COUNT_BIG(*) FROM [stg].[customers];
INSERT @counts SELECT N'stg', N'orders', COUNT_BIG(*) FROM [stg].[orders];
INSERT @counts SELECT N'stg', N'order_items', COUNT_BIG(*) FROM [stg].[order_items];
INSERT @counts SELECT N'stg', N'order_payments', COUNT_BIG(*) FROM [stg].[order_payments];
INSERT @counts SELECT N'stg', N'order_reviews', COUNT_BIG(*) FROM [stg].[order_reviews];
INSERT @counts SELECT N'stg', N'products', COUNT_BIG(*) FROM [stg].[products];
INSERT @counts SELECT N'stg', N'sellers', COUNT_BIG(*) FROM [stg].[sellers];
INSERT @counts SELECT N'stg', N'geolocation_zip', COUNT_BIG(*) FROM [stg].[geolocation_zip];
INSERT @counts SELECT N'stg', N'product_category_translation', COUNT_BIG(*) FROM [stg].[product_category_translation];
INSERT @counts SELECT N'dw', N'dim_date', COUNT_BIG(*) FROM [dw].[dim_date];
INSERT @counts SELECT N'dw', N'dim_customer', COUNT_BIG(*) FROM [dw].[dim_customer];
INSERT @counts SELECT N'dw', N'dim_product', COUNT_BIG(*) FROM [dw].[dim_product];
INSERT @counts SELECT N'dw', N'dim_seller', COUNT_BIG(*) FROM [dw].[dim_seller];
INSERT @counts SELECT N'dw', N'dim_order_status', COUNT_BIG(*) FROM [dw].[dim_order_status];
INSERT @counts SELECT N'dw', N'dim_payment_method', COUNT_BIG(*) FROM [dw].[dim_payment_method];
INSERT @counts SELECT N'dw', N'fact_order', COUNT_BIG(*) FROM [dw].[fact_order];
INSERT @counts SELECT N'dw', N'fact_order_item', COUNT_BIG(*) FROM [dw].[fact_order_item];
INSERT @counts SELECT N'dw', N'fact_payment', COUNT_BIG(*) FROM [dw].[fact_payment];
INSERT @counts SELECT N'audit', N'etl_run', COUNT_BIG(*) FROM [audit].[etl_run];
INSERT @counts SELECT N'audit', N'etl_task', COUNT_BIG(*) FROM [audit].[etl_task];
INSERT @counts SELECT N'dq', N'data_quality_issue', COUNT_BIG(*) FROM [dq].[data_quality_issue];
INSERT @counts SELECT N'dq', N'reconciliation_result', COUNT_BIG(*) FROM [dq].[reconciliation_result];
IF EXISTS (SELECT 1 FROM @counts c JOIN @expected e ON c.schema_name=e.schema_name AND c.table_name=e.table_name WHERE c.actual_rows<>e.expected_rows)
BEGIN
    SELECT e.schema_name,e.table_name,e.expected_rows,c.actual_rows FROM @expected e JOIN @counts c ON c.schema_name=e.schema_name AND c.table_name=e.table_name WHERE c.actual_rows<>e.expected_rows;
    THROW 51205, 'Unexpected pre-ETL records; no synthetic tests attempted.', 1;
END;
IF (SELECT MIN(calendar_date) FROM dw.dim_date)<>'20160101' OR (SELECT MAX(calendar_date) FROM dw.dim_date)<>'20201231'
 OR NOT EXISTS (SELECT 1 FROM dw.dim_payment_method WHERE payment_method_key=0 AND payment_type IS NULL AND payment_method_label='Unknown')
    THROW 51206, 'Seeded dimensions do not match required baseline.', 1;
SELECT SUM(actual_rows) AS PreETLRows FROM @counts;
PRINT 'PASS: Physical inventory and pre-ETL seed baseline.';

-- Expected constraint violations are statement-level errors; XACT_ABORT OFF
-- allows continuing the test transaction. Unexpected errors roll back and fail.
SET XACT_ABORT OFF;
DECLARE @customer INT, @status INT, @run BIGINT, @tests INT=0;
BEGIN TRY
    BEGIN TRANSACTION;
    INSERT dw.dim_customer (customer_id,customer_unique_id) VALUES ('__TEST_CUSTOMER__','__TEST_IDENTITY__');
    SET @customer=CONVERT(INT,SCOPE_IDENTITY());
    INSERT dw.dim_order_status (order_status) VALUES ('__TEST_STATUS__');
    SET @status=CONVERT(INT,SCOPE_IDENTITY());
    INSERT dw.fact_order (order_id,customer_key,purchase_date_key,order_status_key,order_purchase_timestamp,order_estimated_delivery_date,latest_review_score)
    VALUES ('__TEST_ORDER__',@customer,20160101,@status,'20160101','20160102',5);
    SET @tests+=1;
    PRINT 'PASS: Valid fact insertion.';
    BEGIN TRY
        INSERT dw.fact_order (order_id,customer_key,purchase_date_key,order_status_key,order_purchase_timestamp,order_estimated_delivery_date) VALUES ('__TEST_ORDER__',@customer,20160101,@status,'20160101','20160102');
        THROW 51210, 'Unexpected acceptance: Duplicate fact key.', 1;
    END TRY
    BEGIN CATCH
        IF ERROR_NUMBER() NOT IN (2601,2627) OR XACT_STATE()<>1 THROW;
        SET @tests+=1;
        PRINT 'PASS: Duplicate fact key rejected.';
    END CATCH;
    BEGIN TRY
        INSERT dw.fact_order (order_id,customer_key,purchase_date_key,order_status_key,order_purchase_timestamp,order_estimated_delivery_date) VALUES ('__TEST_BAD_FK__',-1,20160101,@status,'20160101','20160102');
        THROW 51210, 'Unexpected acceptance: Invalid customer reference.', 1;
    END TRY
    BEGIN CATCH
        IF ERROR_NUMBER()<>547 OR CHARINDEX('FK_fact_order_customer',ERROR_MESSAGE())=0 OR XACT_STATE()<>1 THROW;
        SET @tests+=1;
        PRINT 'PASS: Invalid customer reference rejected.';
    END CATCH;
    BEGIN TRY
        INSERT dw.fact_order (order_id,customer_key,purchase_date_key,order_status_key,order_purchase_timestamp,order_estimated_delivery_date,latest_review_score) VALUES ('__TEST_BAD_REVIEW__',@customer,20160101,@status,'20160101','20160102',6);
        THROW 51210, 'Unexpected acceptance: Invalid review score.', 1;
    END TRY
    BEGIN CATCH
        IF ERROR_NUMBER()<>547 OR CHARINDEX('CK_fact_order_review_score',ERROR_MESSAGE())=0 OR XACT_STATE()<>1 THROW;
        SET @tests+=1;
        PRINT 'PASS: Invalid review score rejected.';
    END CATCH;
    INSERT audit.etl_run (load_mode) VALUES ('FULL');
    SET @run=CONVERT(BIGINT,SCOPE_IDENTITY());
    INSERT dq.reconciliation_result (run_id,comparison_scope,metric_name,source_value,target_value,tolerance)
    VALUES (@run,'TEST','exact',13221498.11,13221498.11,0),
           (@run,'TEST','mismatch',100,99,0);
    IF NOT EXISTS (SELECT 1 FROM dq.reconciliation_result WHERE run_id=@run AND metric_name='exact' AND variance=0 AND is_pass=1)
        THROW 51211, 'Exact reconciliation calculation failed.', 1;
    SET @tests+=1;
    PRINT 'PASS: Exact reconciliation computed PASS.';
    IF NOT EXISTS (SELECT 1 FROM dq.reconciliation_result WHERE run_id=@run AND metric_name='mismatch' AND variance=-1 AND is_pass=0)
        THROW 51212, 'Mismatch reconciliation calculation failed.', 1;
    SET @tests+=1;
    PRINT 'PASS: Mismatch reconciliation computed FAIL.';
    BEGIN TRY
        INSERT dq.reconciliation_result (run_id,comparison_scope,metric_name,source_value,target_value,tolerance)
        VALUES (@run,'TEST','negative tolerance',1,1,-1);
        THROW 51213, 'Negative tolerance unexpectedly accepted.', 1;
    END TRY
    BEGIN CATCH
        IF ERROR_NUMBER()<>547 OR CHARINDEX('CK_dq_recon_tolerance',ERROR_MESSAGE())=0 OR XACT_STATE()<>1 THROW;
        SET @tests+=1;
        PRINT 'PASS: Negative tolerance rejected.';
    END CATCH;
    ROLLBACK TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE()<>0 ROLLBACK TRANSACTION;
    SET XACT_ABORT ON;
    THROW;
END CATCH;
SET XACT_ABORT ON;

-- Check that every table has the same exact count as before the tests.
DECLARE @after TABLE (schema_name SYSNAME,table_name SYSNAME,actual_rows BIGINT);
INSERT @after SELECT N'stg', N'customers', COUNT_BIG(*) FROM [stg].[customers];
INSERT @after SELECT N'stg', N'orders', COUNT_BIG(*) FROM [stg].[orders];
INSERT @after SELECT N'stg', N'order_items', COUNT_BIG(*) FROM [stg].[order_items];
INSERT @after SELECT N'stg', N'order_payments', COUNT_BIG(*) FROM [stg].[order_payments];
INSERT @after SELECT N'stg', N'order_reviews', COUNT_BIG(*) FROM [stg].[order_reviews];
INSERT @after SELECT N'stg', N'products', COUNT_BIG(*) FROM [stg].[products];
INSERT @after SELECT N'stg', N'sellers', COUNT_BIG(*) FROM [stg].[sellers];
INSERT @after SELECT N'stg', N'geolocation_zip', COUNT_BIG(*) FROM [stg].[geolocation_zip];
INSERT @after SELECT N'stg', N'product_category_translation', COUNT_BIG(*) FROM [stg].[product_category_translation];
INSERT @after SELECT N'dw', N'dim_date', COUNT_BIG(*) FROM [dw].[dim_date];
INSERT @after SELECT N'dw', N'dim_customer', COUNT_BIG(*) FROM [dw].[dim_customer];
INSERT @after SELECT N'dw', N'dim_product', COUNT_BIG(*) FROM [dw].[dim_product];
INSERT @after SELECT N'dw', N'dim_seller', COUNT_BIG(*) FROM [dw].[dim_seller];
INSERT @after SELECT N'dw', N'dim_order_status', COUNT_BIG(*) FROM [dw].[dim_order_status];
INSERT @after SELECT N'dw', N'dim_payment_method', COUNT_BIG(*) FROM [dw].[dim_payment_method];
INSERT @after SELECT N'dw', N'fact_order', COUNT_BIG(*) FROM [dw].[fact_order];
INSERT @after SELECT N'dw', N'fact_order_item', COUNT_BIG(*) FROM [dw].[fact_order_item];
INSERT @after SELECT N'dw', N'fact_payment', COUNT_BIG(*) FROM [dw].[fact_payment];
INSERT @after SELECT N'audit', N'etl_run', COUNT_BIG(*) FROM [audit].[etl_run];
INSERT @after SELECT N'audit', N'etl_task', COUNT_BIG(*) FROM [audit].[etl_task];
INSERT @after SELECT N'dq', N'data_quality_issue', COUNT_BIG(*) FROM [dq].[data_quality_issue];
INSERT @after SELECT N'dq', N'reconciliation_result', COUNT_BIG(*) FROM [dq].[reconciliation_result];
IF EXISTS (SELECT * FROM @after EXCEPT SELECT * FROM @counts)
 OR EXISTS (SELECT * FROM @counts EXCEPT SELECT * FROM @after)
    THROW 51214, 'Rollback row-count verification failed.', 1;
SET @tests+=1;
PRINT 'PASS: Synthetic test records rolled back.';
SELECT @tests AS BehavioralTestsPassed, SUM(actual_rows) AS FinalWarehouseRows FROM @after;
IF @tests<>8 THROW 51215, 'Behavioral test count mismatch.', 1;
PRINT 'PASS: Pre-ETL physical warehouse acceptance.';
