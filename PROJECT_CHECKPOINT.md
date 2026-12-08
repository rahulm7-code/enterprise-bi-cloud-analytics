# Project 4 — Enterprise Business Intelligence & Cloud Analytics

## Project Status

- Started: December 2026
- Status: In development
- Portfolio: Professional Portfolio 2026–2027
- Current phase: Phase 2 — design validation passed; design milestone commit and push pending.

## Business Objective

Extend the completed Olist SQL Business Analysis project through automated ETL, dimensional data warehousing, data quality, Power BI reporting and cloud analytics.

## Related Repository

https://github.com/rahulm7-code/sql-business-analysis

## Architecture Decisions

- Reuse the existing Olist dataset and relational core as the source.
- Preserve existing KPI definitions, analytical grain, customer identity, latest-review selection and geographic aggregation decisions.
- Do not modify the original source database.
- Use a separate repository and data warehouse.
- Implement locally before cloud deployment.
- Exclude raw data, credentials and virtual environments from GitHub.
- Simulate incremental arrivals using historical data.
- Consider slowly changing dimensions during modeling; simulated changes must be explicitly labeled.
- Keep Microsoft Fabric conditional on account access; no paid resources without approval.

## Technical Environment

- Operating system: Windows
- Python: 3.14.10
- Git: 2.56.1
- pyodbc: 5.5.0
- ODBC Driver: 18 for SQL Server
- SQL Server instance: `.\SQLEXPRESS`
- Source database: `OlistBusinessAnalysis`
- Target database: `OlistEnterpriseDW` (planned)
- Pandas: 3.1.2
- NumPy: 2.5.5
- Virtual environment: `.venv` (verified)
- Dependency management: `requirements.txt` (verified)
- Source connectivity from virtual environment: Verified
- Source order count: 99441
- Microsoft Fabric: Access unverified

## Project Repository

- Name: enterprise-bi-cloud-analytics
- Local directory: `github_projects/enterprise-bi-cloud-analytics`
- Remote: https://github.com/rahulm7-code/enterprise-bi-cloud-analytics
- Branch: main (tracks origin/main)
- Initial commit and push: Verified (`730ad39`)
- Foundation documentation correction: Verified (`5cadbd5`); remote Markdown inspected and local working tree clean at that milestone.

## Proposed Warehouse Schemas

- `stg`: Source data landing
- `dw`: Dimensional data model
- `audit`: ETL execution tracking
- `dq`: Data quality and reconciliation

Proposed facts: `fact_order` (order grain), `fact_order_item` (item grain), `fact_payment` (payment-record grain). Six dimensions and the three fact grains are defined in `docs/dimensional_model.md`; exact initial column contracts are in `docs/source_to_target_mapping.md`. The logical diagram shows 12 primary purchase-date and other dimension relationships; physical constraints and any additional date roles remain pending.

## Verified Source Baseline

| Core table | Records |
| --- | ---: |
| customers | 99441 |
| orders | 99441 |
| order_items | 112650 |
| order_payments | 103886 |
| order_reviews | 99224 |
| products | 32951 |
| sellers | 3095 |
| geolocation_zip | 19015 |
| product_category_translation | 71 |

## Verified KPI Baseline

- Delivered orders: 96478
- Delivered merchandise revenue: 13221498.11
- Delivered freight value: 2198275.64
- Variance from original project: 0% for these three KPIs

## Verified Design Validation

- Local execution: `sqlcmd -S .\SQLEXPRESS -E -C -d OlistBusinessAnalysis -b -i tests\validate_source_design.sql -W`.
- Source metadata: 54 expected columns, 54 actual columns, 0 differences.
- Business key checks: all 10 tested key groups have zero duplicates.
- Required source relationships: all six have zero orphan rows.
- Customer records: 99,441; distinct stable customer identities: 96,096.
- Purchase timestamps: 2016-09-04 21:15:19 through 2018-10-17 17:30:18.
- Calendar coverage: 2016-01-01 through 2020-12-31 inclusive (1,827 dates); latest shipping limit is 2020-04-09. Retain and investigate outlying dates in DQ, without changing source data.
- Review cardinality: 99,224 source review rows, 98,673 orders with reviews, 551 additional reviews excluded by latest-review selection at order grain. All reviews remain in source/staging.
- Payment types: boleto 19,784; credit_card 76,795; debit_card 1,529; not_defined 3; voucher 5,775. Unknown payment member reserved separately.
- Order statuses: approved 2; canceled 625; created 5; delivered 96,478; invoiced 314; processing 301; shipped 1,107; unavailable 609.
- SQL validation reported PASS; aggregate null warning is expected for optional timestamps.
- Design artifacts exist locally; Mermaid visual rendering and physical warehouse/ETL acceptance tests are pending.

## Progress

- [x] Development environment verification
- [x] SQL Server connectivity
- [x] Python database connectivity
- [x] Business domain and dataset selection
- [x] Source file and table availability
- [x] Source data baseline reconciliation
- [x] Initial architecture definition
- [x] Local repository initialization verified
- [x] GitHub repository creation
- [x] Remote repository configuration
- [x] Repository structure
- [x] .gitignore configuration
- [x] Virtual environment and dependencies
- [x] Source connectivity from virtual environment
- [x] Initial commit and push
- [x] Corrected README and checkpoint publication verified
- [x] Business and technical requirements defined
- [x] Dimensional model defined
- [x] Logical schema diagram prepared
- [x] Source-to-target mapping defined
- [x] Local source design validation passed
- [ ] Phase 2 design milestone commit and push verified
- [ ] Data warehouse implementation
- [ ] ETL implementation
- [ ] Data quality automation
- [ ] Incremental loading
- [ ] Power BI implementation
- [ ] Cloud access and deployment
- [ ] Testing and documentation
- [ ] Final GitHub publication
- [ ] Resume and interview preparation

## Next Step

Stage and commit the Phase 2 design artifacts, source validation script and this checkpoint; push to origin/main and verify a clean working tree. Then begin Phase 3, Step 3.1: create `OlistEnterpriseDW` and its `stg`, `dw`, `audit` and `dq` schemas using a guarded, repeatable `sql/01_create_warehouse.sql` script. No target database or warehouse tables have been created yet. Cloud access remains unverified.

## Working Method

Complete one implementation step at a time: explain, execute, verify and update the checkpoint at major milestones. Preserve completed projects and use logical Git commits. Record only demonstrated skills and verified outcomes for resume and interview preparation.
