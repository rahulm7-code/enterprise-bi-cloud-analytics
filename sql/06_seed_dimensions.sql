/*
Project 4 - Enterprise Business Intelligence & Cloud Analytics
Step 3.6 - Seed the calendar and reserved unknown payment member.
Contract: docs/source_to_target_mapping.md, section 3.
Run against OlistEnterpriseDW with sqlcmd -b.
No source writes; no destructive operations or source business-data loads.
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
    THROW 51060, 'Incorrect database context. Dimension seeding stopped.', 1;
IF OBJECT_ID(N'dw.dim_date', N'U') IS NULL
   OR OBJECT_ID(N'dw.dim_payment_method', N'U') IS NULL
    THROW 51061, 'Required dimensions are missing. Run Step 3.3.', 1;

DECLARE @calendar_start DATE = '20160101',
        @calendar_end DATE = '20201231',
        @date_rows_inserted INT = 0,
        @unknown_rows_inserted INT = 0,
        @identity_insert_on BIT = 0;

-- Build the exact calendar contract independently of existing target rows.
DECLARE @calendar TABLE (
    date_key INT PRIMARY KEY,
    calendar_date DATE NOT NULL UNIQUE,
    calendar_year SMALLINT NOT NULL,
    calendar_quarter TINYINT NOT NULL,
    month_number TINYINT NOT NULL,
    day_of_month TINYINT NOT NULL,
    month_name VARCHAR(15) NOT NULL,
    year_month_key INT NOT NULL
);

;WITH dates AS (
    SELECT @calendar_start AS calendar_date
    UNION ALL
    SELECT DATEADD(DAY, 1, calendar_date)
    FROM dates
    WHERE calendar_date < @calendar_end
)
INSERT INTO @calendar
    (date_key, calendar_date, calendar_year, calendar_quarter,
     month_number, day_of_month, month_name, year_month_key)
SELECT YEAR(calendar_date) * 10000 + MONTH(calendar_date) * 100 + DAY(calendar_date),
       calendar_date,
       YEAR(calendar_date), DATEPART(QUARTER, calendar_date),
       MONTH(calendar_date), DAY(calendar_date),
       CASE MONTH(calendar_date)
           WHEN 1 THEN 'January' WHEN 2 THEN 'February'
           WHEN 3 THEN 'March' WHEN 4 THEN 'April'
           WHEN 5 THEN 'May' WHEN 6 THEN 'June'
           WHEN 7 THEN 'July' WHEN 8 THEN 'August'
           WHEN 9 THEN 'September' WHEN 10 THEN 'October'
           WHEN 11 THEN 'November' WHEN 12 THEN 'December'
       END,
       YEAR(calendar_date) * 100 + MONTH(calendar_date)
FROM dates
OPTION (MAXRECURSION 0);

IF (SELECT COUNT(*) FROM @calendar) <> 1827
    THROW 51062, 'Calendar generation did not produce 1827 dates.', 1;

BEGIN TRY
    BEGIN TRANSACTION;

    -- Insert only missing dates; preserve existing rows and any future extensions.
    INSERT INTO dw.dim_date
        (date_key, calendar_date, calendar_year, calendar_quarter,
         month_number, day_of_month, month_name, year_month_key)
    SELECT c.date_key, c.calendar_date, c.calendar_year, c.calendar_quarter,
           c.month_number, c.day_of_month, c.month_name, c.year_month_key
    FROM @calendar AS c
    WHERE NOT EXISTS (
        SELECT 1 FROM dw.dim_date AS d WITH (UPDLOCK, HOLDLOCK)
        WHERE d.date_key = c.date_key
    );
    SET @date_rows_inserted = @@ROWCOUNT;

    -- Key 0 is reserved ONLY for missing or blank payment types.
    -- Actual source category 'not_defined' will receive a positive key in ETL.
    IF NOT EXISTS (
        SELECT 1 FROM dw.dim_payment_method WITH (UPDLOCK, HOLDLOCK)
        WHERE payment_method_key = 0
    )
    BEGIN
        SET IDENTITY_INSERT dw.dim_payment_method ON;
        SET @identity_insert_on = 1;
        INSERT INTO dw.dim_payment_method
            (payment_method_key, payment_type, payment_method_label)
        VALUES (0, NULL, 'Unknown');
        SET @unknown_rows_inserted = @@ROWCOUNT;
        SET IDENTITY_INSERT dw.dim_payment_method OFF;
        SET @identity_insert_on = 0;
    END;

    -- Check every required date and its attributes, not only the row count.
    -- An existing inconsistent member is an error, not silently overwritten.
    IF EXISTS (
        SELECT date_key, calendar_date, calendar_year, calendar_quarter,
               month_number, day_of_month, month_name, year_month_key
        FROM @calendar
        EXCEPT
        SELECT date_key, calendar_date, calendar_year, calendar_quarter,
               month_number, day_of_month,
               month_name COLLATE DATABASE_DEFAULT, year_month_key
        FROM dw.dim_date
    )
        THROW 51063, 'Calendar coverage or attributes do not match the contract.', 1;

    IF (SELECT COUNT(*) FROM dw.dim_date
        WHERE calendar_date BETWEEN @calendar_start AND @calendar_end) <> 1827
        THROW 51064, 'Unexpected calendar count in the required date range.', 1;

    IF (SELECT COUNT(*) FROM dw.dim_date
        WHERE MONTH(calendar_date) = 2 AND DAY(calendar_date) = 29
          AND calendar_date BETWEEN @calendar_start AND @calendar_end) <> 2
        THROW 51065, 'Required leap dates are missing or incorrect.', 1;

    IF NOT EXISTS (
        SELECT 1 FROM dw.dim_payment_method
        WHERE payment_method_key = 0 AND payment_type IS NULL
          AND payment_method_label = 'Unknown'
    ) OR (SELECT COUNT(*) FROM dw.dim_payment_method WHERE payment_type IS NULL) <> 1
        THROW 51066, 'Reserved unknown payment member is missing or inconsistent.', 1;

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0 ROLLBACK TRANSACTION;
    IF @identity_insert_on = 1
        SET IDENTITY_INSERT dw.dim_payment_method OFF;
    THROW;
END CATCH;

SELECT @date_rows_inserted AS CalendarRowsInserted,
       @unknown_rows_inserted AS UnknownMembersInserted;

SELECT MIN(calendar_date) AS CalendarStart,
       MAX(calendar_date) AS CalendarEnd,
       COUNT(*) AS CalendarRows
FROM dw.dim_date
WHERE calendar_date BETWEEN @calendar_start AND @calendar_end;

SELECT calendar_year AS CalendarYear, COUNT(*) AS CalendarRows
FROM dw.dim_date
WHERE calendar_date BETWEEN @calendar_start AND @calendar_end
GROUP BY calendar_year
ORDER BY calendar_year;

SELECT payment_method_key, payment_type, payment_method_label
FROM dw.dim_payment_method
WHERE payment_method_key = 0;

PRINT 'PASS: Required calendar coverage and reserved payment member verified.';
GO
