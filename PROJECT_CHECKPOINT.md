# Project 4 — Enterprise Business Intelligence & Cloud Analytics

## Project Status

- Started: December 2026
- Status: In development
- Portfolio: Professional Portfolio 2026–2027
- Current phase: Phase 3 — physical warehouse implemented and pre-ETL acceptance passed; milestone publication pending. Next: Phase 4, ETL architecture and connectivity.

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
- Target database: `OlistEnterpriseDW` (created; online)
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
- Phase 2 design milestone: Verified (`fba28f7`); remote design documents inspected and local working tree clean at publication.

## Implemented Warehouse Schemas

- `stg`: Source data landing
- `dw`: Dimensional data model
- `audit`: ETL execution tracking
- `dq`: Data quality and reconciliation

Implemented facts: `fact_order` (order grain), `fact_order_item` (item grain), `fact_payment` (payment-record grain). Six dimensions and the three fact grains are defined in `docs/dimensional_model.md`; exact initial column contracts are in `docs/source_to_target_mapping.md`. The logical diagram shows 12 primary purchase-date and other dimension relationships; physical constraints for these 12 relationships are verified. Additional date roles remain a reporting-design decision.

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
- Design artifacts published and verified on GitHub; Mermaid visual rendering and ETL acceptance testing remain pending. Physical pre-ETL acceptance passed (see below).

## Verified Physical Warehouse Implementation (Phase 3)

Target `OlistEnterpriseDW` is online. All six SQL setup scripts have executed successfully. The final pre-ETL acceptance script passed locally on December 8, 2026.

| Schema | Tables | Columns |
| --- | ---: | ---: |
| stg | 9 | 54 |
| dw | 9 | 76 |
| audit | 2 | 19 |
| dq | 2 | 19 |
| Total | 22 | 168 |

- 13 primary keys, 15 trusted non-cascading foreign keys (12 dimensional and 3 operational), and 11 enabled trusted check constraints.
- Staging preserves source columns, types and nullability without identity generation or landing PK/FK/check constraints. Staging metadata differences: 0.
- Six dimensions: 39 columns, five identity keys, six primary keys, five natural-key constraints and one filtered unique payment-method index. Three facts: 37 columns, three primary keys, 12 dimension FKs and a review-score check. Metadata differences: 0.
- Four operational tables: `audit.etl_run`, `audit.etl_task`, `dq.data_quality_issue`, `dq.reconciliation_result`; 38 columns, four primary keys, three foreign keys, eight checks and two persisted computed reconciliation columns (`variance`, `is_pass`). Metadata differences: 0.
- Seeded 1,827 continuous calendar rows (2016-01-01 through 2020-12-31) and payment-method key 0 (`NULL`, `Unknown`). No business data loaded. Pre- and post-test total: 1,828 rows.
- Eight behavioral tests passed: valid fact insertion; duplicate fact key rejection; invalid customer reference rejection; invalid review score rejection; exact reconciliation PASS; mismatch reconciliation FAIL; negative tolerance rejection; synthetic test rollback. Identity counters can advance on rollback; gaps are acceptable.
- Repeat runs for scripts 01–04 verified from supplied logs. Initial audit and seed executions passed; separate repeat-run logs for 05–06 were not pasted (expected outputs were reported). Final integrated acceptance passed.
- Troubleshooting: error 468 resolved by `kc.type COLLATE DATABASE_DEFAULT = k.key_type` in `sql/03_create_dimensions.sql`. Error 1934 resolved by setting QUOTED_IDENTIFIER, ANSI_NULLS, ANSI_PADDING, ANSI_WARNINGS, ARITHABORT and CONCAT_NULL_YIELDS_NULL ON, NUMERIC_ROUNDABORT OFF in `sql/05_create_audit_dq.sql`. Apply the relevant session settings in future Python writer connections and SQL scripts.
- Acceptance command: `sqlcmd -S .\SQLEXPRESS -E -C -d OlistEnterpriseDW -b -i tests\validate_warehouse.sql -W`. This is a **pre-ETL-only** test: it expects all business and operational tables empty and only the seed rows present; do not use it as a post-load acceptance test.
- Phase 3 files are local and ready for publication after staging checks. The Phase 2 design documents remain the logical design baseline; their historical status statements predate implementation.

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
- [x] Phase 2 design milestone commit and push verified
- [x] Step 3.1: Warehouse database and four schemas created; initial execution passed
- [x] Step 3.1: Repeat execution verified
- [x] Step 3.2: Nine staging tables and 54-column contract verified, including repeat execution
- [x] Step 3.3: Six dimensions created and repeat execution verified
- [x] Step 3.4: Three facts created and repeat execution verified
- [x] Step 3.5: Audit and DQ tables created and structural checks passed
- [x] Step 3.6: Calendar and unknown payment member seeded and verified
- [x] Step 3.7: Physical warehouse acceptance (8/8 behavioral tests)
- [x] Data warehouse implementation
- [ ] Phase 3 milestone commit and push verified
- [ ] ETL implementation
- [ ] Data quality automation
- [ ] Incremental loading
- [ ] Power BI implementation
- [ ] Cloud access and deployment
- [ ] Testing and documentation
- [ ] Final GitHub publication
- [ ] Resume and interview preparation

## Next Step

Stage README.md, PROJECT_CHECKPOINT.md, the six SQL setup scripts and tests/validate_warehouse.sql. Check the staged diff, commit and push the Phase 3 milestone, and verify the clean working tree and remote commit. Then begin Phase 4, Step 4.1: design the ETL execution flow and configurable Python/pyodbc source and target connections with explicit database context checks, SQL session settings, Windows authentication and no committed secrets. Establish audit lifecycle, transaction boundaries and explicit source column lists before extraction/loading. Source operations remain read-only. No staging or fact business data has been loaded. Full/incremental replay, DQ detection and source-to-warehouse KPI reconciliation remain pending. Microsoft Fabric access remains unverified.

## Working Method

Complete one implementation step at a time: explain, execute, verify and update the checkpoint at major milestones. Preserve completed projects and use logical Git commits. Record only demonstrated skills and verified outcomes for resume and interview preparation.
