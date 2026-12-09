# Enterprise Business Intelligence & Cloud Analytics

**Enterprise Data Warehousing | ETL | Data Quality | SQL Server | Python | Power BI | DAX | Cloud Analytics**

An enterprise analytics portfolio project extending relational business analysis into a reproducible data warehousing and business intelligence solution using the Olist Brazilian E-Commerce dataset.

## Project Status

**In development — physical warehouse and ETL pipeline implemented and locally accepted.** Phases 1–4 are technically complete. The populated SQL Server warehouse, automated quality checks, full and bounded historical replay workflows, durable audit logging and executive KPI reconciliation have been verified locally. Power BI, DAX and conditional cloud implementation are next.

## Project Background & Progression

This project builds upon the completed [SQL Business Analysis — Olist E-Commerce](https://github.com/rahulm7-code/sql-business-analysis) project, which established:

- Reproducible data acquisition and profiling.
- SQL Server staging and relational data modeling.
- Data quality validation and business KPI definitions.
- Commercial, customer and operational analysis.
- Evidence-based business recommendations.

The original source database and analytical work are preserved.

## Business Problem

Transactional systems support operational processes rather than consolidated analytical reporting. Organizations need reliable data pipelines, standardized KPI definitions, dimensional models and centralized reporting to support consistent business decisions. This project models a solution that transforms operational e-commerce data into validated, analytics-ready datasets and reports.

## Project Objectives

- Implement repeatable ETL pipelines using Python and SQL.
- Design a dimensional data warehouse with appropriate fact-table grains.
- Automate data quality checks and source-to-target reconciliation.
- Track ETL execution, record counts and processing errors.
- Simulate incremental data arrivals using historical data.
- Develop a Power BI semantic model, DAX measures and interactive dashboards.
- Extend the solution to Microsoft Fabric, subject to access.
- Document business requirements, architecture and testing.

## Solution Architecture

Local-first architecture (warehouse and ETL implemented; reporting and cloud planned):

```mermaid
flowchart TD
    A[Olist CSV dataset] --> B[Existing SQL Server source]
    B --> C[OlistBusinessAnalysis - core schema]
    C -->|Read-only extraction| D[Python ETL pipeline]
    D --> E[Warehouse staging layer]
    E --> F[Transformation and data quality]
    F --> G[Dimensional data warehouse]
    D --> H[ETL audit logs]
    F --> I[Data quality and reconciliation]
    G -.-> J[Power BI semantic model - planned]
    J -.-> K[DAX and interactive dashboards - planned]
    G -.-> L[Microsoft Fabric - planned]
    L -.-> M[Cloud analytics - planned]
```

## Database Architecture

Source: `OlistBusinessAnalysis` (existing; this project uses read-only operations, not a separately enforced read-only login).

Target: `OlistEnterpriseDW` (implemented and online on local SQL Server Express).

| Schema | Responsibility |
| --- | --- |
| `stg` | Extracted source records |
| `dw` | Dimensional facts and dimensions |
| `audit` | ETL execution and processing history |
| `dq` | Data quality and reconciliation results |

### Implemented Fact Tables

| Fact table | Analytical grain |
| --- | --- |
| `fact_order` | One row per order |
| `fact_order_item` | One row per order item |
| `fact_payment` | One row per payment record |

Separate analytical grains prevent duplication of financial and operational measures across one-to-many relationships. Existing customer identity, review selection, geographic aggregation and KPI definitions are preserved.

## Physical Warehouse and Acceptance Results

| Schema | Tables | Columns |
| --- | ---: | ---: |
| `stg` | 9 | 54 |
| `dw` | 9 | 76 |
| `audit` | 2 | 19 |
| `dq` | 2 | 19 |
| **Total** | **22** | **168** |

Local pre-ETL validation passed: 13 primary keys, 15 trusted non-cascading foreign keys, 11 trusted check constraints and 8/8 behavioral tests. The date dimension covers 2016-01-01 through 2020-12-31 (1,827 dates). A single reserved unknown payment-method member uses key 0. Synthetic test records were rolled back; the final total remained 1,828 seed rows. That was the pre-ETL baseline; the current warehouse is populated as described below.

The audit schema contains `etl_run` and `etl_task`. The data quality schema contains `data_quality_issue` and `reconciliation_result`, with persisted computed variance and pass/fail results. The Python pipeline now writes durable execution and DQ evidence on a separate operational connection.

Design artifacts: [requirements](docs/requirements.md), [dimensional model](docs/dimensional_model.md), [source-to-target mapping](docs/source_to_target_mapping.md) and [Mermaid relationship diagram](diagrams/star_schema.mmd). These documents represent the Phase 2 design baseline. Source validation: [validate_source_design.sql](tests/validate_source_design.sql); warehouse acceptance: [validate_warehouse.sql](tests/validate_warehouse.sql).

## Verified Source Data Baseline

| Source table | Record count |
| --- | ---: |
| Customers | 99,441 |
| Orders | 99,441 |
| Order items | 112,650 |
| Payments | 103,886 |
| Reviews | 99,224 |
| Products | 32,951 |
| Sellers | 3,095 |
| Geolocation ZIP prefixes | 19,015 |
| Product category translations | 71 |

## Verified Business KPI Baseline

| KPI | Source value |
| --- | ---: |
| Delivered orders | 96,478 |
| Delivered merchandise revenue | 13,221,498.11 |
| Delivered freight value | 2,198,275.64 |
| Average order value | 137.04 |
| Customers with delivered purchases | 93,358 |
| Repeat customer rate | 3.00% |
| 90-day repeat purchase rate | 2.28% |
| On-time delivery rate | 93.23% |
| Average delivery duration (days) | 12.50 |
| Average review score | 4.16 |
| Low-review rate | 12.81% |

These values match the completed SQL Business Analysis project at its defined report precision. See the KPI reconciliation documentation for all 34 comparisons and their denominators. Monetary values retain the source dataset's currency units.

## Implemented ETL and Verified Results

Python orchestrates bounded pyodbc extraction, parameterized staging inserts, set-based SQL transformations, data quality and reconciliation. A separate audit connection persists evidence independently of the business transaction. Full publication is blocked on validation errors; successful business changes commit together. SCD Type 1 updates preserve surrogate keys. Historical replay processes order cohorts and their related records without resetting the warehouse.

| Business layer | Stored rows |
| --- | ---: |
| Staging (9 tables) | 569,774 |
| Dimensions (6 tables) | 137,328 |
| Facts (3 tables) | 315,977 |
| **Total** | **1,023,079** |

Stored rows include staging copies and derived records; this is not a count of independent business transactions. Operational rows are excluded.

| Verified control | Result |
| --- | --- |
| Python unit tests | 113/113 passed |
| DQ rules | 43 evaluated; 0 blocking findings, 1,128 warning hits |
| Executive KPI comparisons | 34/34 at original report precision |
| Enhanced full ETL | 53/53 reconciliations |
| Incremental replay | 51/51 per run |
| Historical execution evidence | 6 successful runs, 2 controlled failures |
| Simulated missing facts | 21,352 restored; unchanged replay inserted/updated 0 |

Warning hits are not distinct affected records. Source anomalies are retained rather than silently corrected. The final read-only acceptance also verified mapped dimension/fact sets, shared fact keys, three source/staging monetary totals and seven fact baseline metrics.

### Measured local execution results

| Scenario | Elapsed seconds |
| --- | ---: |
| Extraction only | 2.19 |
| Full staging refresh (two runs) | 73.47 / 70.89 |
| Initial dimension load | 9.15 |
| Initial fact load | 25.43 |
| Enhanced full ETL (run 5) | 106.61 |
| January 2018 replay (run 7) | 30.56 |
| February 2018 simulated restoration (run 8) | 31.75 |
| February 2018 unchanged replay (run 9) | 25.90 |

The three incremental runs averaged 29.40 seconds, 72.4% shorter than full run 5 on this local environment. Cohort workloads are smaller; this is not a controlled throughput benchmark or production SLA.

### Audit and failure recovery evidence

| Run | Scenario | Status | Passed / total comparisons |
| --- | --- | --- | ---: |
| 2 | Full ETL | SUCCEEDED | 19/19 |
| 3 | Duplicate-key injection | FAILED (controlled) | 12/12 |
| 4 | Recovery | SUCCEEDED | 19/19 |
| 5 | Enhanced full ETL | SUCCEEDED | 53/53 |
| 6 | KPI discrepancy injection | FAILED (controlled) | 51/53 |
| 7 | January replay | SUCCEEDED | 51/51 |
| 8 | February simulated restoration | SUCCEEDED | 51/51 |
| 9 | February replay | SUCCEEDED | 51/51 |

Both injected failures rolled back business changes while retaining audit records. Run 6 persisted on-time orders variance -1 and shipping-breached late-rate variance +0.01 percentage points. Final acceptance verified the eight selected histories and current restored baseline. Run IDs are specific to the development database, not fixed identifiers for new installations.

Details: [KPI reconciliation](docs/kpi_reconciliation.md), [incremental replay](docs/incremental_replay.md), [post-load acceptance](docs/pipeline_acceptance.md).

### Scope and limitations

The source is a fixed historical snapshot and source-read-only behavior is enforced by application design, not separate database permissions. Full and incremental ETL assume a single writer. Incremental mode is a bounded replay/restoration simulation on the populated warehouse, not production CDC or an initial incremental load. Count/financial reconciliation does not prove raw byte-level equality; mapped set checks reuse production projections and executive KPI comparisons use original report precision. Independent audit logging is not a distributed atomic commit; hard-crash recovery and uncertain commit outcomes require inspection. Power BI and Fabric are not yet implemented.

## Planned Business Intelligence Reports

| Report | Analytical focus |
| --- | --- |
| Executive Overview | Merchandise revenue, order volume, average order value, growth and monthly trends |
| Fulfillment & Logistics | On-time delivery, duration, late deliveries, freight efficiency and seller shipping-limit breaches |
| Customer Experience | Repeat purchases, retention, review scores and delivery performance |
| Marketplace Performance | Product categories, seller concentration, geography and commercial trends |

## Technology Stack

| Technology | Application |
| --- | --- |
| SQL Server | Source system and data warehouse |
| T-SQL | Modeling, transformations and validation |
| Python | ETL orchestration and automation |
| Pandas / NumPy | Available dependencies for profiling; core ETL uses pyodbc and SQL |
| pyodbc | Database connectivity |
| Power Query | Planned semantic model data preparation |
| Power BI | Planned business intelligence and visualization |
| DAX | Planned analytical measures and business KPIs |
| Microsoft Fabric | Planned cloud analytics implementation |
| Git and GitHub | Version control and documentation |

Power BI and Microsoft Fabric implementation remain pending.

## Development Environment

- Windows, Python 3.14.10, SQL Server Express and Microsoft ODBC Driver 18 for SQL Server.
- Project-specific Python virtual environment with pinned dependencies in `requirements.txt`.

### Python Environment Setup

```cmd
git clone https://github.com/rahulm7-code/enterprise-bi-cloud-analytics.git
cd enterprise-bi-cloud-analytics
py -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
```

The source database can be reproduced using the original [SQL Business Analysis repository](https://github.com/rahulm7-code/sql-business-analysis).

### Warehouse Setup (Windows CMD)

Run the following in repository root using a local SQL Server Express instance and Windows authentication. `-b` makes sqlcmd return a failure code on SQL errors; stop on any failure. `-C` trusts the local server certificate for development only. Change the instance name if needed.

```cmd
sqlcmd -S .\SQLEXPRESS -E -C -d master -b -i sql\01_create_warehouse.sql -W
sqlcmd -S .\SQLEXPRESS -E -C -d OlistEnterpriseDW -b -i sql\02_create_staging.sql -W
sqlcmd -S .\SQLEXPRESS -E -C -d OlistEnterpriseDW -b -i sql\03_create_dimensions.sql -W
sqlcmd -S .\SQLEXPRESS -E -C -d OlistEnterpriseDW -b -i sql\04_create_facts.sql -W
sqlcmd -S .\SQLEXPRESS -E -C -d OlistEnterpriseDW -b -i sql\05_create_audit_dq.sql -W
sqlcmd -S .\SQLEXPRESS -E -C -d OlistEnterpriseDW -b -i sql\06_seed_dimensions.sql -W
sqlcmd -S .\SQLEXPRESS -E -C -d OlistEnterpriseDW -b -i tests\validate_warehouse.sql -W
```

The final validation is intentionally for a freshly initialized, **pre-ETL** warehouse only. It uses rollback-protected synthetic tests; identity counters may advance. For a populated warehouse, use the post-load acceptance command below instead.

## Run the ETL (Windows CMD)

Reproduce the original source database including its analytics views before running the pipeline. The tracked `config/settings.example.json` provides local defaults; copy it to ignored `config/settings.local.json` if the instance differs. The database names are guarded. Windows integrated authentication and local certificate trust are configured for development.

```cmd
python -m unittest discover -s tests -p "test_*.py" -v
python -m src.check_connections
python -m src.check_extraction
python -m src.run_etl
python -m src.check_reconciliation
python -m src.check_acceptance
```

`run_etl` writes the warehouse and operational history; the other checks are read-only with respect to business data. For a populated fixed baseline, the following optional commands deliberately exercise rollback and replay. Run one at a time; stop on unexpected errors. They retain operational evidence, including intentionally FAILED runs.

```cmd
python -m src.run_etl --self-test
python -m src.run_etl --kpi-self-test
python -m src.run_incremental --start 2018-01-01 --end 2018-02-01
python -m src.run_incremental --start 2018-02-01 --end 2018-03-01 --simulate-missing
python -m src.run_incremental --start 2018-02-01 --end 2018-03-01
python -m src.check_acceptance
```

The development evidence check was `python -m src.check_acceptance --evidence-runs 2 3 4 5 6 7 8 9`. Do not assume those IDs on another database. For a generic current-state check, omit the evidence option. To reproduce the specific eight-run history from scratch, use the acceptance documentation and the corresponding chronological run IDs, including the earlier 19-check implementation version where applicable.

## Repository Structure

```text
enterprise-bi-cloud-analytics/
├── cloud/
├── config/
├── data/
├── diagrams/
├── docs/
├── powerbi/
├── sql/
├── src/
├── tests/
├── .gitignore
├── PROJECT_CHECKPOINT.md
├── README.md
└── requirements.txt
```

Empty directories are not tracked by Git and will appear as implementation files are added.

## Implementation Roadmap

- [x] Development environment verification
- [x] Source database connectivity
- [x] Source data and KPI baseline validation
- [x] Initial architecture definition
- [x] Python dependency management
- [x] Initial repository publication
- [x] Business and technical requirements
- [x] Dimensional data modeling
- [x] Enterprise data warehouse implementation
- [x] Pre-ETL physical warehouse acceptance (8/8 behavioral tests)
- [x] ETL pipeline development
- [x] Data quality and reconciliation automation
- [x] Incremental loading simulation (bounded historical replay)
- [ ] Power BI semantic model and dashboards
- [ ] Cloud analytics implementation (subject to access)
- [x] Local ETL integration and post-load acceptance testing
- [ ] Reporting and cloud integration testing and validation
- [ ] Final documentation and portfolio presentation

## Dataset & Disclaimer

This independent professional portfolio project uses the public Brazilian E-Commerce Dataset by Olist, available through Kaggle. Raw datasets, database backups, credentials and generated local files are excluded from version control. No proprietary employer or client data is included. Historical data arrivals and any simulated scenarios will be identified as such.
