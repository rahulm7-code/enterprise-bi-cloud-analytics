# Enterprise BI & Cloud Analytics — Requirements

**Project:** Enterprise BI & Cloud Analytics (Olist)\
**Version:** 0.1 — proposed implementation baseline\
**Status:** Requirements defined for review; implementation and acceptance testing pending.

## 1. Business context and objective

Extend the completed [SQL Business Analysis — Olist E-Commerce](https://github.com/rahulm7-code/sql-business-analysis) project into a reproducible enterprise analytics solution. The simulated marketplace needs consistent management reporting without repeatedly querying operational tables, manually reconciling metrics, or risking inflated results from joins at incompatible grains.

The solution will extract data from the existing `OlistBusinessAnalysis.core` schema, load a separate `OlistEnterpriseDW` warehouse, and provide a validated Power BI semantic model. Cloud implementation in Microsoft Fabric is conditional on access and approval. This is an independent portfolio implementation, not a deployed client system.

## 2. Stakeholders and business requirements

The following stakeholder roles are representative of a simulated enterprise, not actual interviewed users.

| ID | Stakeholder | Business requirement | Acceptance evidence |
| --- | --- | --- | --- |
| BR-01 | Executive management | Consistent commercial performance and trends | Executive report reconciled to source KPIs |
| BR-02 | Fulfillment and logistics | Visibility into delivery reliability, shipping-limit breaches and freight efficiency | Fulfillment report validated against established SQL definitions |
| BR-03 | Customer experience | Understand repeat purchasing, review scores and delivery-related experience | Customer report uses stable customer identity and latest-review policy |
| BR-04 | Marketplace operations | Evaluate product categories, sellers and geographic performance | Marketplace report preserves item-level attribution and avoids duplicated order totals |
| BR-05 | Data and BI team | Repeatable, auditable data processing and reliable metrics | ETL logs, data quality findings and reconciliation results available |

## 3. Scope and constraints

In scope: read-only extraction from the existing relational core; warehouse staging, dimensional model, audit and data quality schemas; full and simulated incremental loads; data mapping and validation; Power BI Desktop semantic model, DAX and four reporting pages; documentation and automated tests. Fabric is a conditional extension after local validation.

Out of scope: modifying the original source database or rebuilding the completed SQL analysis project; live production integrations, real-time CDC, paid cloud resources without approval, predictive modeling, and unsupported business measures (e.g., profit margins, refunds, returns or sales target attainment). Slowly changing dimensions will be evaluated during modeling; any demonstration of changes must be explicitly synthetic.

## 4. Functional requirements

| ID | Requirement | Acceptance criteria / planned verification |
| --- | --- | --- |
| FR-01 | Extract the nine existing core tables using configurable Python/ODBC connectivity. | Source data is read without writes; full extraction counts match Section 7 for the fixed baseline snapshot. |
| FR-02 | Load source-aligned staging tables in the separate target database. | Each full-load staging table reconciles to the corresponding extracted source table; any exceptions are logged. |
| FR-03 | Build a dimensional warehouse with separate order, order-item and payment facts and shared dimensions where appropriate. | Unique business keys at each fact grain; foreign keys resolve or use a documented unknown-member policy; no unaccounted dropped rows. |
| FR-04 | Preserve existing customer identity and review selection rules. | Repeat purchases use `customer_unique_id`; at most one selected latest review contributes per order, with deterministic handling of ties verified against the original policy. |
| FR-05 | Preserve established geographic aggregation and source anomaly handling. | Use the existing ZIP-level core data; identify missing or invalid data and document metric-specific eligibility rules rather than silently correcting the source. |
| FR-06 | Support repeatable full loads. | Re-running against the same snapshot leaves the same business-key population and KPI values without duplicates. |
| FR-07 | Simulate incremental arrivals using chronological order cohorts and their related records. | At least two non-overlapping batches, plus a replay, load without duplicate facts; final accumulated facts and KPIs reconcile to the equivalent full-load scope. Historical replay is not real CDC or proof of historical change tracking. |
| FR-08 | Execute data quality checks for required keys, duplicates, referential integrity, invalid timestamps and relevant payment anomalies. | Seeded test violations are detected; actual source anomalies are recorded with rule, affected entity and disposition. Blocking violations prevent successful publication of affected data. |
| FR-09 | Record execution audit information. | Each ETL run has a unique run ID, start/end times, status, counts by relevant stage and error details when applicable. |
| FR-10 | Reconcile source, staging and warehouse data at the correct grain. | Three headline KPIs match Section 7 exactly for the full historical snapshot. Other metrics match the approved source SQL definitions at equivalent scope and precision. |
| FR-11 | Build a Power BI semantic model and explicit DAX measures. | Relationships and measures are validated for intended filter contexts; measures do not multiply values across incompatible fact grains. |
| FR-12 | Create Executive, Fulfillment, Customer Experience and Marketplace reporting pages. | Each page answers its associated business requirements; totals and representative filtered results are checked against equivalent SQL results. |
| FR-13 | Implement a Fabric analytics extension if suitable access is available. | If enabled, document the actual cloud data flow and reconcile a defined dataset and its KPIs to the local warehouse. If unavailable, document the limitation and do not claim deployment. |

## 5. Non-functional requirements

| ID | Requirement | Acceptance criteria / planned verification |
| --- | --- | --- |
| NFR-01 | Source protection and isolation | All ETL source operations are read-only; target writes are limited to `OlistEnterpriseDW`. No original project objects are altered. |
| NFR-02 | Reproducibility | Document prerequisites, configuration, execution order and pinned Python dependencies; a clean setup can reproduce the documented baseline using the original project source. |
| NFR-03 | Security and repository hygiene | Use local Windows authentication for development; no credentials, raw datasets, backups or local environment files are committed. Local certificate-trust settings are not a production security recommendation. |
| NFR-04 | Reliability and recovery | Failed runs are not marked successful; use documented transaction and restart boundaries and test recovery without introducing duplicate business keys. |
| NFR-05 | Maintainability | Separate configuration, ETL orchestration, SQL scripts, tests and reporting artifacts; document grains, mappings and key decisions. |
| NFR-06 | Observability and performance | Capture run duration and row counts for full and incremental tests. Establish measured local performance before setting an SLA; no unsupported production throughput claim. |
| NFR-07 | Analytical consistency | Apply explicit date roles, status filters, eligibility conditions and aggregation grains. Document unavailable metrics or unsupported filter combinations. |

## 6. Analytical requirements and KPI rules

The original [KPI definitions](https://github.com/rahulm7-code/sql-business-analysis/blob/main/docs/kpi_definitions.md) and SQL analysis modules are the reference. Exact eligibility filters, date semantics, review tie handling and rounding will be checked against the source SQL during mapping and measure development. No new KPI formula should silently override the original project.

| Metric family | Required rule |
| --- | --- |
| Delivered merchandise revenue | Sum item prices for delivered orders; not net revenue or profit. |
| Delivered freight value | Sum item freight values for delivered orders for the headline baseline. |
| Delivered orders and AOV | Count distinct delivered orders; AOV is delivered merchandise value divided by distinct delivered orders. |
| Product and seller performance | Attribute merchandise and freight at order-item grain; orders may have multiple products and sellers. |
| Payments | Preserve the payment-record grain (`order_id`, `payment_sequential`); do not equate payments with merchandise value. |
| Customer repeat behavior | Use stable `customer_unique_id`; apply the established delivered-order scope and observation window for repeat metrics. |
| Delivery performance | Use valid order-level timestamps and the existing on-time and shipping-limit definitions; preserve exclusions and distinguish missing values from zero. |
| Customer reviews | Use the established latest-review selection for order-level experience metrics; retain appropriate valid-review denominators. |
| Geographic analysis | Reuse representative ZIP-prefix coordinates from the core; straight-line distance is not a carrier-route distance. |

The facts will retain separate grains; no direct raw join of order items, payments and reviews may be used to aggregate revenue or review metrics. Product/seller filters on order-level measures require explicit semantic handling during model design. Monetary values retain the source dataset's currency units.

## 7. Verified acceptance baseline

These counts and values were verified locally during Phase 1. They apply to the current complete historical source snapshot, not a partial incremental batch.

| Source core table | Rows |
| --- | ---: |
| customers | 99,441 |
| orders | 99,441 |
| order_items | 112,650 |
| order_payments | 103,886 |
| order_reviews | 99,224 |
| products | 32,951 |
| sellers | 3,095 |
| geolocation_zip | 19,015 |
| product_category_translation | 71 |

| Headline KPI | Expected full-snapshot result |
| --- | ---: |
| Delivered orders | 96,478 |
| Delivered merchandise revenue | 13,221,498.11 |
| Delivered freight value | 2,198,275.64 |

Full-load acceptance requires zero unexplained variance for these three measures, using exact monetary precision of two decimal places. Staging counts are not automatically target fact counts for transformed entities such as reviews or dimensions; their reconciliation must account for all intended grain changes and documented dispositions.

## 8. Verification and design dependencies

Requirements are identified by ID so later mapping, SQL, ETL tests and report checks can reference them without duplicating this document. Acceptance remains pending until implementation evidence is recorded. The next deliverable is the detailed dimensional model: confirm source columns and keys, select dimension grains and date roles, define fact relationships and establish historical-load behavior before creating warehouse tables.
