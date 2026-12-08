/*
Project 4 - Enterprise Business Intelligence & Cloud Analytics
Step 3.5 - Audit and data quality infrastructure
Requirements: FR-08, FR-09, FR-10, NFR-04, NFR-06.
Run against OlistEnterpriseDW with sqlcmd -b. No source writes or data loads.

Operational contract:
- Create run/task records with RUNNING status; finalize status and end time together.
- FULL runs have no batch bounds; INCREMENTAL runs use [batch_start, batch_end).
- Counts are nullable until measured; zero is an observed count, not a default.
- Record quality findings and dispositions without changing the source.
- Reconciliation variance = target - source; tolerance defaults to zero.
- Persist run/failure diagnostics outside the business-load transaction in the ETL
  implementation so a rollback does not erase its own failure evidence.
- SQL Server does not guarantee that a run's status reflects its children's status;
  the pipeline must enforce that behavior and test it during Phase 4.
*/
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
    THROW 51050, 'Incorrect database context. Audit/DQ setup stopped.', 1;
IF SCHEMA_ID(N'audit') IS NULL OR SCHEMA_ID(N'dq') IS NULL
    THROW 51051, 'Required audit or dq schema is missing. Run Step 3.1.', 1;

BEGIN TRY
    BEGIN TRANSACTION;

    IF OBJECT_ID(N'audit.etl_run', N'U') IS NULL
    BEGIN
        CREATE TABLE audit.etl_run
        (
            [run_id] BIGINT IDENTITY(1,1) NOT NULL,
            [load_mode] VARCHAR(15) NOT NULL,
            [batch_start] DATETIME2(0) NULL,
            [batch_end] DATETIME2(0) NULL,
            [started_at_utc] DATETIME2(3) NOT NULL DEFAULT SYSUTCDATETIME(),
            [ended_at_utc] DATETIME2(3) NULL,
            [status] VARCHAR(15) NOT NULL DEFAULT 'RUNNING',
            [error_message] NVARCHAR(4000) NULL,
            CONSTRAINT [PK_etl_run] PRIMARY KEY ([run_id]),
            CONSTRAINT [CK_etl_run_mode] CHECK (load_mode IN ('FULL', 'INCREMENTAL')),
            CONSTRAINT [CK_etl_run_batch] CHECK ((load_mode = 'FULL' AND batch_start IS NULL AND batch_end IS NULL) OR (load_mode = 'INCREMENTAL' AND batch_start IS NOT NULL AND batch_end IS NOT NULL AND batch_start < batch_end)),
            CONSTRAINT [CK_etl_run_status] CHECK ((status = 'RUNNING' AND ended_at_utc IS NULL) OR (status IN ('SUCCEEDED', 'FAILED') AND ended_at_utc IS NOT NULL AND ended_at_utc >= started_at_utc))
        );
        PRINT 'Created audit.etl_run.';
    END
    ELSE
        PRINT 'Retaining audit.etl_run.';

    IF OBJECT_ID(N'audit.etl_task', N'U') IS NULL
    BEGIN
        CREATE TABLE audit.etl_task
        (
            [task_id] BIGINT IDENTITY(1,1) NOT NULL,
            [run_id] BIGINT NOT NULL,
            [stage_name] VARCHAR(50) NOT NULL,
            [entity_name] VARCHAR(128) NOT NULL,
            [started_at_utc] DATETIME2(3) NOT NULL DEFAULT SYSUTCDATETIME(),
            [ended_at_utc] DATETIME2(3) NULL,
            [status] VARCHAR(15) NOT NULL DEFAULT 'RUNNING',
            [extracted_count] BIGINT NULL,
            [loaded_count] BIGINT NULL,
            [rejected_count] BIGINT NULL,
            [error_message] NVARCHAR(4000) NULL,
            CONSTRAINT [PK_etl_task] PRIMARY KEY ([task_id]),
            CONSTRAINT [FK_etl_task_run] FOREIGN KEY ([run_id]) REFERENCES audit.etl_run ([run_id]),
            CONSTRAINT [CK_etl_task_status] CHECK ((status = 'RUNNING' AND ended_at_utc IS NULL) OR (status IN ('SUCCEEDED', 'FAILED', 'SKIPPED') AND ended_at_utc IS NOT NULL AND ended_at_utc >= started_at_utc)),
            CONSTRAINT [CK_etl_task_counts] CHECK ((extracted_count IS NULL OR extracted_count >= 0) AND (loaded_count IS NULL OR loaded_count >= 0) AND (rejected_count IS NULL OR rejected_count >= 0))
        );
        PRINT 'Created audit.etl_task.';
    END
    ELSE
        PRINT 'Retaining audit.etl_task.';

    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id = OBJECT_ID(N'audit.etl_task') AND name = N'IX_etl_task_run_id')
        CREATE INDEX [IX_etl_task_run_id] ON audit.etl_task ([run_id]);

    IF OBJECT_ID(N'dq.data_quality_issue', N'U') IS NULL
    BEGIN
        CREATE TABLE dq.data_quality_issue
        (
            [issue_id] BIGINT IDENTITY(1,1) NOT NULL,
            [run_id] BIGINT NOT NULL,
            [rule_id] VARCHAR(50) NOT NULL,
            [source_entity] VARCHAR(128) NOT NULL,
            [business_key] NVARCHAR(250) NULL,
            [severity] VARCHAR(10) NOT NULL,
            [observed_detail] NVARCHAR(4000) NOT NULL,
            [disposition] VARCHAR(20) NOT NULL,
            [detected_at_utc] DATETIME2(3) NOT NULL DEFAULT SYSUTCDATETIME(),
            CONSTRAINT [PK_data_quality_issue] PRIMARY KEY ([issue_id]),
            CONSTRAINT [FK_data_quality_issue_run] FOREIGN KEY ([run_id]) REFERENCES audit.etl_run ([run_id]),
            CONSTRAINT [CK_dq_issue_severity] CHECK (severity IN ('INFO', 'WARNING', 'ERROR')),
            CONSTRAINT [CK_dq_issue_disposition] CHECK (disposition IN ('RETAINED', 'REJECTED', 'BLOCKED', 'REVIEW_REQUIRED'))
        );
        PRINT 'Created dq.data_quality_issue.';
    END
    ELSE
        PRINT 'Retaining dq.data_quality_issue.';

    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id = OBJECT_ID(N'dq.data_quality_issue') AND name = N'IX_data_quality_issue_run_id')
        CREATE INDEX [IX_data_quality_issue_run_id] ON dq.data_quality_issue ([run_id]);

    IF OBJECT_ID(N'dq.reconciliation_result', N'U') IS NULL
    BEGIN
        CREATE TABLE dq.reconciliation_result
        (
            [reconciliation_id] BIGINT IDENTITY(1,1) NOT NULL,
            [run_id] BIGINT NOT NULL,
            [comparison_scope] VARCHAR(40) NOT NULL,
            [metric_name] VARCHAR(128) NOT NULL,
            [source_value] DECIMAL(28,4) NOT NULL,
            [target_value] DECIMAL(28,4) NOT NULL,
            [tolerance] DECIMAL(28,4) NOT NULL DEFAULT (0),
            [variance] AS CONVERT(DECIMAL(29,4), target_value - source_value) PERSISTED,
            [is_pass] AS CONVERT(BIT, CASE WHEN ABS(target_value - source_value) <= tolerance THEN 1 ELSE 0 END) PERSISTED,
            [checked_at_utc] DATETIME2(3) NOT NULL DEFAULT SYSUTCDATETIME(),
            CONSTRAINT [PK_reconciliation_result] PRIMARY KEY ([reconciliation_id]),
            CONSTRAINT [FK_reconciliation_result_run] FOREIGN KEY ([run_id]) REFERENCES audit.etl_run ([run_id]),
            CONSTRAINT [CK_dq_recon_tolerance] CHECK (tolerance >= 0)
        );
        PRINT 'Created dq.reconciliation_result.';
    END
    ELSE
        PRINT 'Retaining dq.reconciliation_result.';

    IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE object_id = OBJECT_ID(N'dq.reconciliation_result') AND name = N'IX_reconciliation_result_run_id')
        CREATE INDEX [IX_reconciliation_result_run_id] ON dq.reconciliation_result ([run_id]);


    -- Validate the mapped columns using object IDs and database-default collation.
    DECLARE @expected TABLE (
        table_name SYSNAME, column_name SYSNAME, type_name SYSNAME,
        max_length SMALLINT, [precision] TINYINT NULL, scale TINYINT NULL,
        is_nullable BIT NULL, is_identity BIT, is_computed BIT
    );
    INSERT @expected VALUES
        (N'audit.etl_run', N'run_id', N'bigint', 8, NULL, NULL, 0, 1, 0),
        (N'audit.etl_run', N'load_mode', N'varchar', 15, NULL, NULL, 0, 0, 0),
        (N'audit.etl_run', N'batch_start', N'datetime2', 6, NULL, 0, 1, 0, 0),
        (N'audit.etl_run', N'batch_end', N'datetime2', 6, NULL, 0, 1, 0, 0),
        (N'audit.etl_run', N'started_at_utc', N'datetime2', 7, NULL, 3, 0, 0, 0),
        (N'audit.etl_run', N'ended_at_utc', N'datetime2', 7, NULL, 3, 1, 0, 0),
        (N'audit.etl_run', N'status', N'varchar', 15, NULL, NULL, 0, 0, 0),
        (N'audit.etl_run', N'error_message', N'nvarchar', 8000, NULL, NULL, 1, 0, 0),
        (N'audit.etl_task', N'task_id', N'bigint', 8, NULL, NULL, 0, 1, 0),
        (N'audit.etl_task', N'run_id', N'bigint', 8, NULL, NULL, 0, 0, 0),
        (N'audit.etl_task', N'stage_name', N'varchar', 50, NULL, NULL, 0, 0, 0),
        (N'audit.etl_task', N'entity_name', N'varchar', 128, NULL, NULL, 0, 0, 0),
        (N'audit.etl_task', N'started_at_utc', N'datetime2', 7, NULL, 3, 0, 0, 0),
        (N'audit.etl_task', N'ended_at_utc', N'datetime2', 7, NULL, 3, 1, 0, 0),
        (N'audit.etl_task', N'status', N'varchar', 15, NULL, NULL, 0, 0, 0),
        (N'audit.etl_task', N'extracted_count', N'bigint', 8, NULL, NULL, 1, 0, 0),
        (N'audit.etl_task', N'loaded_count', N'bigint', 8, NULL, NULL, 1, 0, 0),
        (N'audit.etl_task', N'rejected_count', N'bigint', 8, NULL, NULL, 1, 0, 0),
        (N'audit.etl_task', N'error_message', N'nvarchar', 8000, NULL, NULL, 1, 0, 0),
        (N'dq.data_quality_issue', N'issue_id', N'bigint', 8, NULL, NULL, 0, 1, 0),
        (N'dq.data_quality_issue', N'run_id', N'bigint', 8, NULL, NULL, 0, 0, 0),
        (N'dq.data_quality_issue', N'rule_id', N'varchar', 50, NULL, NULL, 0, 0, 0),
        (N'dq.data_quality_issue', N'source_entity', N'varchar', 128, NULL, NULL, 0, 0, 0),
        (N'dq.data_quality_issue', N'business_key', N'nvarchar', 500, NULL, NULL, 1, 0, 0),
        (N'dq.data_quality_issue', N'severity', N'varchar', 10, NULL, NULL, 0, 0, 0),
        (N'dq.data_quality_issue', N'observed_detail', N'nvarchar', 8000, NULL, NULL, 0, 0, 0),
        (N'dq.data_quality_issue', N'disposition', N'varchar', 20, NULL, NULL, 0, 0, 0),
        (N'dq.data_quality_issue', N'detected_at_utc', N'datetime2', 7, NULL, 3, 0, 0, 0),
        (N'dq.reconciliation_result', N'reconciliation_id', N'bigint', 8, NULL, NULL, 0, 1, 0),
        (N'dq.reconciliation_result', N'run_id', N'bigint', 8, NULL, NULL, 0, 0, 0),
        (N'dq.reconciliation_result', N'comparison_scope', N'varchar', 40, NULL, NULL, 0, 0, 0),
        (N'dq.reconciliation_result', N'metric_name', N'varchar', 128, NULL, NULL, 0, 0, 0),
        (N'dq.reconciliation_result', N'source_value', N'decimal', 13, 28, 4, 0, 0, 0),
        (N'dq.reconciliation_result', N'target_value', N'decimal', 13, 28, 4, 0, 0, 0),
        (N'dq.reconciliation_result', N'tolerance', N'decimal', 13, 28, 4, 0, 0, 0),
        (N'dq.reconciliation_result', N'variance', N'decimal', 17, 29, 4, NULL, 0, 1),
        (N'dq.reconciliation_result', N'is_pass', N'bit', 1, NULL, NULL, NULL, 0, 1),
        (N'dq.reconciliation_result', N'checked_at_utc', N'datetime2', 7, NULL, 3, 0, 0, 0);

    DECLARE @tables TABLE (object_id INT PRIMARY KEY);
    INSERT @tables VALUES
        (OBJECT_ID(N'audit.etl_run')), (OBJECT_ID(N'audit.etl_task')),
        (OBJECT_ID(N'dq.data_quality_issue')), (OBJECT_ID(N'dq.reconciliation_result'));

    DECLARE @actual_columns INT = (SELECT COUNT(*) FROM sys.columns c JOIN @tables t ON c.object_id = t.object_id);
    DECLARE @metadata_differences INT;
    SELECT @metadata_differences = COUNT(*)
    FROM @expected e
    LEFT JOIN sys.columns c
        ON c.object_id = OBJECT_ID(e.table_name)
        AND c.name COLLATE DATABASE_DEFAULT = e.column_name COLLATE DATABASE_DEFAULT
    WHERE c.column_id IS NULL OR c.user_type_id <> TYPE_ID(e.type_name)
        OR c.max_length <> e.max_length
        OR (e.[precision] IS NOT NULL AND c.[precision] <> e.[precision])
        OR (e.scale IS NOT NULL AND c.scale <> e.scale)
        OR (e.is_nullable IS NOT NULL AND c.is_nullable <> e.is_nullable)
        OR c.is_identity <> e.is_identity OR c.is_computed <> e.is_computed;

    DECLARE @expected_columns INT = (SELECT COUNT(*) FROM @expected);
    SELECT (SELECT COUNT(*) FROM @tables) AS OperationalTables,
        @expected_columns AS ExpectedColumns, @actual_columns AS ActualColumns,
        @metadata_differences AS MetadataDifferences;
    IF @metadata_differences <> 0 OR @actual_columns <> @expected_columns
        THROW 51052, 'Audit/DQ column contract mismatch.', 1;

    -- Verify exact single-column primary keys, not merely constraint names.
    DECLARE @pk TABLE (table_id INT, column_id INT);
    INSERT @pk VALUES
        (OBJECT_ID(N'audit.etl_run'), COLUMNPROPERTY(OBJECT_ID(N'audit.etl_run'), N'run_id', 'ColumnId')),
        (OBJECT_ID(N'audit.etl_task'), COLUMNPROPERTY(OBJECT_ID(N'audit.etl_task'), N'task_id', 'ColumnId')),
        (OBJECT_ID(N'dq.data_quality_issue'), COLUMNPROPERTY(OBJECT_ID(N'dq.data_quality_issue'), N'issue_id', 'ColumnId')),
        (OBJECT_ID(N'dq.reconciliation_result'), COLUMNPROPERTY(OBJECT_ID(N'dq.reconciliation_result'), N'reconciliation_id', 'ColumnId'));
    DECLARE @verified_pk INT = (
        SELECT COUNT(*) FROM @pk e
        JOIN sys.indexes i ON i.object_id = e.table_id AND i.is_primary_key = 1 AND i.is_disabled = 0
        JOIN sys.index_columns ic ON ic.object_id = i.object_id AND ic.index_id = i.index_id
            AND ic.key_ordinal = 1 AND ic.column_id = e.column_id
        WHERE NOT EXISTS (SELECT 1 FROM sys.index_columns x WHERE x.object_id = i.object_id
                          AND x.index_id = i.index_id AND x.key_ordinal > 1)
    );

    -- Verify each operational child points to audit.etl_run.run_id.
    DECLARE @verified_fk INT = (
        SELECT COUNT(*) FROM sys.foreign_keys fk
        JOIN sys.foreign_key_columns fkc ON fkc.constraint_object_id = fk.object_id
        WHERE fk.parent_object_id IN (OBJECT_ID(N'audit.etl_task'), OBJECT_ID(N'dq.data_quality_issue'), OBJECT_ID(N'dq.reconciliation_result'))
            AND fk.referenced_object_id = OBJECT_ID(N'audit.etl_run')
            AND fkc.parent_column_id = COLUMNPROPERTY(fk.parent_object_id, 'run_id', 'ColumnId')
            AND fkc.referenced_column_id = COLUMNPROPERTY(fk.referenced_object_id, 'run_id', 'ColumnId')
            AND fk.is_disabled = 0 AND fk.is_not_trusted = 0
            AND fk.delete_referential_action = 0 AND fk.update_referential_action = 0
            AND NOT EXISTS (SELECT 1 FROM sys.foreign_key_columns x WHERE x.constraint_object_id = fk.object_id AND x.constraint_column_id > 1)
    );
    DECLARE @actual_fk INT = (SELECT COUNT(*) FROM sys.foreign_keys fk JOIN @tables t ON t.object_id = fk.parent_object_id);
    DECLARE @fk_parents INT = (SELECT COUNT(DISTINCT fk.parent_object_id) FROM sys.foreign_keys fk JOIN @tables t ON t.object_id = fk.parent_object_id);

    DECLARE @checks TABLE (table_id INT, constraint_id INT);
    INSERT @checks VALUES
        (OBJECT_ID(N'audit.etl_run'), OBJECT_ID(N'audit.CK_etl_run_mode', N'C')),
        (OBJECT_ID(N'audit.etl_run'), OBJECT_ID(N'audit.CK_etl_run_batch', N'C')),
        (OBJECT_ID(N'audit.etl_run'), OBJECT_ID(N'audit.CK_etl_run_status', N'C')),
        (OBJECT_ID(N'audit.etl_task'), OBJECT_ID(N'audit.CK_etl_task_status', N'C')),
        (OBJECT_ID(N'audit.etl_task'), OBJECT_ID(N'audit.CK_etl_task_counts', N'C')),
        (OBJECT_ID(N'dq.data_quality_issue'), OBJECT_ID(N'dq.CK_dq_issue_severity', N'C')),
        (OBJECT_ID(N'dq.data_quality_issue'), OBJECT_ID(N'dq.CK_dq_issue_disposition', N'C')),
        (OBJECT_ID(N'dq.reconciliation_result'), OBJECT_ID(N'dq.CK_dq_recon_tolerance', N'C'));
    DECLARE @verified_checks INT = (
        SELECT COUNT(*) FROM @checks e JOIN sys.check_constraints c
            ON c.object_id = e.constraint_id AND c.parent_object_id = e.table_id
        WHERE c.is_disabled = 0 AND c.is_not_trusted = 0
    );
    DECLARE @persisted_computed INT = (
        SELECT COUNT(*) FROM sys.computed_columns
        WHERE object_id = OBJECT_ID(N'dq.reconciliation_result') AND is_persisted = 1
            AND name COLLATE DATABASE_DEFAULT IN (N'variance', N'is_pass')
    );
    SELECT @verified_pk AS VerifiedPrimaryKeys, @verified_fk AS VerifiedForeignKeys,
        @verified_checks AS EnabledTrustedChecks, @persisted_computed AS PersistedComputedColumns;
    IF @verified_pk <> 4 OR @verified_fk <> 3 OR @actual_fk <> 3 OR @fk_parents <> 3
        OR @verified_checks <> 8 OR @persisted_computed <> 2
        THROW 51053, 'Audit/DQ key or constraint validation failed.', 1;

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;

PRINT 'PASS: Four audit/DQ tables and required column and constraint structures verified.';
