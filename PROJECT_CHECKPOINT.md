# Project 4 — Enterprise Business Intelligence & Cloud Analytics

## Project Status

- Started: December 2026
- Status: In development
- Portfolio: Professional Portfolio 2026–2027
- Current phase: Foundation documentation correction; next phase is requirements and dimensional modeling.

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

## Proposed Warehouse Schemas

- `stg`: Source data landing
- `dw`: Dimensional data model
- `audit`: ETL execution tracking
- `dq`: Data quality and reconciliation

Proposed facts: `fact_order` (order grain), `fact_order_item` (item grain), `fact_payment` (payment-record grain). Detailed dimensions, columns and relationships remain pending.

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
- [ ] Corrected README and checkpoint publication verified
- [ ] Business and technical requirements
- [ ] Dimensional model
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

Verify the corrected Markdown documents locally and on GitHub. Once verified, mark the documentation correction complete and begin Phase 2: business and technical requirements, followed by dimensional modeling. No target database or warehouse tables have been created yet.

## Working Method

Complete one implementation step at a time: explain, execute, verify and update the checkpoint at major milestones. Preserve completed projects and use logical Git commits. Record only demonstrated skills and verified outcomes for resume and interview preparation.
