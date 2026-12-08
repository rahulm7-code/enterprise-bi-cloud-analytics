# Enterprise Business Intelligence & Cloud Analytics

**Enterprise Data Warehousing | ETL | Data Quality | SQL Server | Python | Power BI | DAX | Cloud Analytics**

An enterprise analytics portfolio project extending relational business analysis into a reproducible data warehousing and business intelligence solution using the Olist Brazilian E-Commerce dataset.

## Project Status

**In development — physical warehouse implemented.** The foundation, requirements, dimensional model, source mapping and local physical warehouse acceptance are complete. The warehouse contains 22 tables and has passed eight behavioral tests. Only calendar and reserved dimension records have been seeded; business data loading, ETL automation, Power BI reporting and conditional cloud implementation remain pending.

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

Proposed local-first architecture:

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
    G --> J[Power BI semantic model]
    J --> K[DAX and interactive dashboards]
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

Separate analytical grains prevent duplication of financial and operational measures across one-to-many relationships. Existing customer identity, review selection, geographic aggregation and KPI definitions will be preserved.

## Physical Warehouse and Acceptance Results

| Schema | Tables | Columns |
| --- | ---: | ---: |
| `stg` | 9 | 54 |
| `dw` | 9 | 76 |
| `audit` | 2 | 19 |
| `dq` | 2 | 19 |
| **Total** | **22** | **168** |

Local pre-ETL validation passed: 13 primary keys, 15 trusted non-cascading foreign keys, 11 trusted check constraints and 8/8 behavioral tests. The date dimension covers 2016-01-01 through 2020-12-31 (1,827 dates). A single reserved unknown payment-method member uses key 0. Synthetic test records were rolled back; the final total remained 1,828 seed rows. Business facts and source landing tables remain empty.

The audit schema contains `etl_run` and `etl_task`. The data quality schema contains `data_quality_issue` and `reconciliation_result`, with persisted computed variance and pass/fail results. Actual pipeline logging and DQ detection are not yet implemented.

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

These values exactly match the completed SQL Business Analysis project and serve as initial source-to-target reconciliation criteria. Monetary values retain the source dataset's currency units.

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
| Pandas | Data processing and validation |
| pyodbc | Database connectivity |
| Power Query | Semantic model data preparation |
| Power BI | Business intelligence and visualization |
| DAX | Analytical measures and business KPIs |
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

The final validation is intentionally for a freshly initialized, **pre-ETL** warehouse only. It uses rollback-protected synthetic tests; identity counters may advance. Post-load reconciliation and ETL execution instructions will be added in Phase 4.

## Planned Repository Structure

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
- [ ] ETL pipeline development
- [ ] Data quality and reconciliation automation
- [ ] Incremental loading simulation
- [ ] Power BI semantic model and dashboards
- [ ] Cloud analytics implementation (subject to access)
- [ ] Integration testing and validation
- [ ] Final documentation and portfolio presentation

## Dataset & Disclaimer

This independent professional portfolio project uses the public Brazilian E-Commerce Dataset by Olist, available through Kaggle. Raw datasets, database backups, credentials and generated local files are excluded from version control. No proprietary employer or client data is included. Historical data arrivals and any simulated scenarios will be identified as such.
