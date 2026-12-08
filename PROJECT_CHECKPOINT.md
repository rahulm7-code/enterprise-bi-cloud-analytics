**# Project 4 — Enterprise Business Intelligence \& Cloud Analytics**



**## Project Status**



**- Started: December 2026**

**- Status: In development**

**- Current phase: Project foundation**



**## Business Objective**



**Build an enterprise analytics solution that extends the**

**completed Olist SQL Business Analysis project through**

**automated ETL, dimensional data warehousing, data quality,**

**Power BI reporting and cloud analytics.**



**## Related Repository**



**https://github.com/rahulm7-code/sql-business-analysis**



**## Architecture Decisions**



**- Reuse the existing Olist dataset.**

**- Preserve existing KPI definitions and modeling decisions.**

**- Do not modify the original source database.**

**- Use a separate repository and data warehouse.**

**- Implement locally before cloud deployment.**

**- Exclude raw data, credentials and virtual environments**

&#x20; **from GitHub.**

**- Simulate incremental arrivals using historical data.**



**## Technical Environment**



**- Operating system: Windows**

**- Python: 3.14.10**

**- Git: 2.56.1**

**- pyodbc: 5.5.0**

**- ODBC Driver: 18 for SQL Server**

**- SQL Server instance: .\\SQLEXPRESS**

**- Source database: OlistBusinessAnalysis**

**- Target database: OlistEnterpriseDW (planned)**

**- Pandas: 3.1.2**

**- NumPy: 2.5.5**

**- Virtual environment: .venv (verified)**

**- Dependency management: requirements.txt**

**- Source connectivity from virtual environment: Verified**

**- Source order count: 99441**

**- Microsoft Fabric: Access unverified**



**## Project Repository**



**- Name: enterprise-bi-cloud-analytics**

**- Local directory: github\_projects/enterprise-bi-cloud-analytics**

**- Remote: https://github.com/rahulm7-code/enterprise-bi-cloud-analytics**

**- Branch: main**

**- Initial commit and push: Pending**



**## Proposed Warehouse Schemas**



**- stg: Source data landing**

**- dw: Dimensional data model**

**- audit: ETL execution tracking**

**- dq: Data quality and reconciliation**



**## Verified Source Baseline**



**| Table | Records |**

**| --- | ---: |**

**| customers | 99441 |**

**| orders | 99441 |**

**| order\_items | 112650 |**

**| order\_payments | 103886 |**

**| order\_reviews | 99224 |**

**| products | 32951 |**

**| sellers | 3095 |**

**| geolocation\_zip | 19015 |**

**| product\_category\_translation | 71 |**



**## Verified KPI Baseline**



**- Delivered orders: 96478**

**- Delivered merchandise revenue: 13221498.11**

**- Delivered freight value: 2198275.64**

**- Variance from original project: 0%**



**## Progress**



**- \[x] Development environment verification**

**- \[x] SQL Server connectivity**

**- \[x] Python database connectivity**

**- \[x] Business domain and dataset selection**

**- \[x] Source file and table availability**

**- \[x] Source data baseline reconciliation**

**- \[x] Initial architecture definition**

**- \[x] Local repository initialization verified**

**- \[x] GitHub repository creation**

**- \[x] Remote repository configuration**

**- \[x] Repository structure**

**- \[x] .gitignore configuration**

**- \[x] Virtual environment and dependencies**

**- \[x] Source connectivity from virtual environment**

**- \[ ] Initial README verification**

**- \[ ] Initial commit and push**

**- \[ ] Business and technical requirements**

**- \[ ] Dimensional model**

**- \[ ] Data warehouse implementation**

**- \[ ] ETL implementation**

**- \[ ] Data quality automation**

**- \[ ] Incremental loading**

**- \[ ] Power BI implementation**

**- \[ ] Cloud access and deployment**

**- \[ ] Testing and documentation**

**- \[ ] Final GitHub publication**

**- \[ ] Resume and interview preparation**



**## Next Step**



**Verify README.md, PROJECT\_CHECKPOINT.md and requirements.txt.**



**Review staged files and perform the initial Git commit**

**and push to the remote main branch.**



**After successful publication, begin business and**

**technical requirements and dimensional data modeling.**



**## Working Method**



**Complete one implementation step at a time.**

**Explain the purpose, execute, verify and update the**

**checkpoint before progressing to the next milestone.**

