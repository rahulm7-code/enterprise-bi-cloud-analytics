

**# Enterprise Business Intelligence \& Cloud Analytics**



**\*\*Enterprise Data Warehousing | ETL | Data Quality | SQL Server | Python | Power BI | DAX | Cloud Analytics\*\***



**An enterprise analytics portfolio project that extends relational business analysis into a scalable, reproducible data warehousing and business intelligence solution using the Olist Brazilian E-Commerce dataset.**



**## Project Status**



**\*\*In Development\*\***



**The development environment, source database connectivity,**

**source data baseline and initial architecture have been**

**verified. Warehouse implementation, ETL pipelines, Power BI**

**reporting and cloud deployment are planned.**



**## Project Background \& Progression**



**This project builds upon the completed**

**\[SQL Business Analysis — Olist E-Commerce](https://github.com/rahulm7-code/sql-business-analysis)**

**project.**



**The original project established:**



**- Reproducible data acquisition and profiling**

**- SQL Server staging and relational data modeling**

**- Data quality validation**

**- Business KPI definitions**

**- Commercial, customer and operational analysis**

**- Evidence-based business recommendations**



**This project extends that foundation into an enterprise**

**analytics architecture without modifying the original**

**source database or duplicating completed analytical work.**



**## Business Problem**



**Enterprise transactional systems are designed primarily**

**to support operational processes rather than consolidated**

**analytical reporting.**



**Organizations require reliable data pipelines, standardized**

**KPI definitions, dimensional models and centralized reporting**

**to support consistent business decisions.**



**This project models an enterprise analytics solution that**

**transforms operational e-commerce data into validated,**

**analytics-ready datasets and business intelligence reports.**



**## Project Objectives**



**- Implement repeatable ETL pipelines using Python and SQL.**

**- Design a dimensional enterprise data warehouse.**

**- Preserve appropriate analytical grain across fact tables.**

**- Implement automated data quality and reconciliation checks.**

**- Track ETL execution, record counts and processing errors.**

**- Simulate incremental data arrivals using historical data.**

**- Develop a Power BI semantic model and DAX measures.**

**- Create interactive business performance dashboards.**

**- Extend the solution to Microsoft Fabric, subject to access.**

**- Document business requirements, architecture and testing.**



**## Solution Architecture**



**The proposed local-first architecture is:**



**```mermaid**

**flowchart TD**

&#x20;   **A\["Olist CSV Dataset"] --> B\["Existing SQL Server Source"]**

&#x20;   **B --> C\["OlistBusinessAnalysis - Core Schema"]**

&#x20;   **C -->|Read-only extraction| D\["Python ETL Pipeline"]**

&#x20;   **D --> E\["Warehouse Staging Layer"]**

&#x20;   **E --> F\["Transformation and Data Quality"]**

&#x20;   **F --> G\["Dimensional Data Warehouse"]**

&#x20;   **D --> H\["ETL Audit Logs"]**

&#x20;   **F --> I\["Data Quality and Reconciliation"]**

&#x20;   **G --> J\["Power BI Semantic Model"]**

&#x20;   **J --> K\["DAX and Interactive Dashboards"]**

&#x20;   **G -.-> L\["Microsoft Fabric - Planned"]**

&#x20;   **L -.-> M\["Cloud Analytics - Planned"]**

**```**



**## Database Architecture**



**### Source Database**



**`OlistBusinessAnalysis`**



**The existing relational source database is reused without**

**modification.**



**### Target Data Warehouse**



**`OlistEnterpriseDW` (planned)**



**| Schema | Responsibility |**

**| --- | --- |**

**| stg | Extracted source records |**

**| dw | Dimensional facts and dimensions |**

**| audit | ETL execution and processing history |**

**| dq | Data quality and reconciliation results |**



**### Proposed Fact Tables**



**| Fact Table | Analytical Grain |**

**| --- | --- |**

**| fact\_order | One row per order |**

**| fact\_order\_item | One row per order item |**

**| fact\_payment | One row per payment record |**



**Separate analytical grains prevent duplication of financial**

**and operational measures across one-to-many relationships.**



**## Verified Source Data Baseline**



**| Source Table | Record Count |**

**| --- | ---: |**

**| Customers | 99,441 |**

**| Orders | 99,441 |**

**| Order Items | 112,650 |**

**| Payments | 103,886 |**

**| Reviews | 99,224 |**

**| Products | 32,951 |**

**| Sellers | 3,095 |**

**| Geolocation ZIP Prefixes | 19,015 |**

**| Product Category Translations | 71 |**



**## Verified Business KPI Baseline**



**| KPI | Source Value |**

**| --- | ---: |**

**| Delivered Orders | 96,478 |**

**| Delivered Merchandise Revenue | 13,221,498.11 |**

**| Delivered Freight Value | 2,198,275.64 |**



**These values match the completed SQL Business Analysis**

**project and will serve as initial source-to-target**

**reconciliation criteria.**



**Monetary values retain the source dataset's currency units.**



**## Planned Business Intelligence Reports**



**### Executive Overview**



**- Merchandise revenue**

**- Order volume**

**- Average order value**

**- Revenue growth and monthly trends**



**### Fulfillment \& Logistics**



**- On-time delivery rate**

**- Delivery duration**

**- Late delivery analysis**

**- Freight efficiency**

**- Seller shipping-limit breaches**



**### Customer Experience**



**- Repeat customer behavior**

**- Customer retention**

**- Review scores**

**- Delivery performance and customer satisfaction**



**### Marketplace Performance**



**- Product category performance**

**- Seller concentration**

**- Geographic performance**

**- Commercial and operational trends**



**## Technology Stack**



**| Technology | Application |**

**| --- | --- |**

**| SQL Server | Source system and data warehouse |**

**| T-SQL | Database modeling, transformations and validation |**

**| Python | ETL orchestration and automation |**

**| Pandas | Data processing and validation |**

**| pyodbc | Database connectivity |**

**| Power Query | Semantic model data preparation |**

**| Power BI | Business intelligence and visualization |**

**| DAX | Analytical measures and business KPIs |**

**| Microsoft Fabric | Planned cloud analytics implementation |**

**| Git and GitHub | Version control and documentation |**



**Power BI and Microsoft Fabric implementation remain pending.**



**## Development Environment**



**- Windows**

**- Python 3.14.10**

**- SQL Server Express**

**- Microsoft ODBC Driver 18 for SQL Server**

**- Project-specific Python virtual environment**



**### Python Environment Setup**



**```bash**

**git clone https://github.com/rahulm7-code/enterprise-bi-cloud-analytics.git**

**cd enterprise-bi-cloud-analytics**

**python -m venv .venv**

**```**



**Activate the virtual environment on Windows:**



**```cmd**

**.venv\\Scripts\\activate.bat**

**```**



**Install dependencies:**



**```bash**

**python -m pip install -r requirements.txt**

**```**



**The source database can be reproduced using the setup**

**instructions in the original SQL Business Analysis repository.**



**Additional warehouse and pipeline setup instructions will**

**be documented as implementation progresses.**



**## Planned Repository Structure**



**```text**

**enterprise-bi-cloud-analytics/**

**├── cloud/**

**├── config/**

**├── data/**

**├── diagrams/**

**├── docs/**

**├── powerbi/**

**├── sql/**

**├── src/**

**├── tests/**

**├── .gitignore**

**├── PROJECT\_CHECKPOINT.md**

**├── README.md**

**└── requirements.txt**

**```**



**## Implementation Roadmap**



**- \[x] Development environment verification**

**- \[x] Source database connectivity**

**- \[x] Source data and KPI baseline validation**

**- \[x] Initial architecture definition**

**- \[x] Python dependency management**

**- \[ ] Business and technical requirements**

**- \[ ] Dimensional data modeling**

**- \[ ] Enterprise data warehouse implementation**

**- \[ ] ETL pipeline development**

**- \[ ] Data quality and reconciliation automation**

**- \[ ] Incremental loading simulation**

**- \[ ] Power BI semantic model and dashboards**

**- \[ ] Cloud analytics implementation**

**- \[ ] Integration testing and validation**

**- \[ ] Final documentation and portfolio presentation**



**## Dataset \& Disclaimer**



**This project uses the public Brazilian E-Commerce Dataset**

**by Olist, available through Kaggle.**



**Raw datasets, database backups, credentials and generated**

**local files are excluded from version control.**



**This is an independent professional portfolio project.**

**No proprietary employer or client data is included.**

**Historical data arrivals and any simulated scenarios are**

**identified as such.**
