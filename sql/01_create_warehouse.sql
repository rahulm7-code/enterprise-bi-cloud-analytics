/*
Project 4: Enterprise Business Intelligence & Cloud Analytics
Step 3.1: Create the isolated warehouse database and schemas.
Requirements: FR-03, NFR-01, NFR-02, NFR-05.
Run with sqlcmd -d master -b -i sql\01_create_warehouse.sql.
No source writes, destructive DDL, or data loading.
*/
SET NOCOUNT ON;
USE [master];
GO

-- CREATE DATABASE must run outside an explicit transaction.
IF DB_ID(N'OlistEnterpriseDW') IS NULL
BEGIN
    EXEC(N'CREATE DATABASE [OlistEnterpriseDW];');
    PRINT 'Created database OlistEnterpriseDW.';
END
ELSE
    PRINT 'Database OlistEnterpriseDW already exists; retaining existing objects.';
GO

IF NOT EXISTS (
    SELECT 1 FROM sys.databases
    WHERE name = N'OlistEnterpriseDW'
      AND state_desc = N'ONLINE'
      AND is_read_only = 0
)
    THROW 51001, 'Target database must be online and writable.', 1;
GO

USE [OlistEnterpriseDW];
GO
SET NOCOUNT ON;
SET XACT_ABORT ON;

-- Guard every target DDL operation with a database context check.
IF DB_NAME() <> N'OlistEnterpriseDW'
    THROW 51002, 'Incorrect database context. Warehouse setup stopped.', 1;

BEGIN TRY
    BEGIN TRANSACTION;

    IF SCHEMA_ID(N'stg') IS NULL
        EXEC(N'CREATE SCHEMA [stg] AUTHORIZATION [dbo];');
    IF SCHEMA_ID(N'dw') IS NULL
        EXEC(N'CREATE SCHEMA [dw] AUTHORIZATION [dbo];');
    IF SCHEMA_ID(N'audit') IS NULL
        EXEC(N'CREATE SCHEMA [audit] AUTHORIZATION [dbo];');
    IF SCHEMA_ID(N'dq') IS NULL
        EXEC(N'CREATE SCHEMA [dq] AUTHORIZATION [dbo];');

    IF (SELECT COUNT(*) FROM sys.schemas
        WHERE name IN (N'stg', N'dw', N'audit', N'dq')) <> 4
        THROW 51003, 'Expected warehouse schemas are missing.', 1;

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0 ROLLBACK TRANSACTION;
    THROW;
END CATCH;

-- Verification: show actual database context and expected schemas.
SELECT DB_NAME() AS DatabaseName,
       DATABASEPROPERTYEX(DB_NAME(), 'Status') AS DatabaseStatus;

SELECT s.name AS SchemaName, USER_NAME(s.principal_id) AS SchemaOwner
FROM sys.schemas AS s
WHERE s.name IN (N'stg', N'dw', N'audit', N'dq')
ORDER BY s.name;

SELECT COUNT(*) AS WarehouseSchemaCount
FROM sys.schemas
WHERE name IN (N'stg', N'dw', N'audit', N'dq');

PRINT 'PASS: Warehouse database and four required schemas are available.';
GO
