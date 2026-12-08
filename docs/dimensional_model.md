# Enterprise BI & Cloud Analytics — Dimensional Model

**Version:** 1.0 — logical design baseline; local source validation passed, physical implementation pending.

## 1. Purpose and architecture

This model implements FR-03 through FR-05 and supports FR-07, FR-10 through FR-12 and NFR-07 in [requirements.md](requirements.md). It extends the existing relational Olist source (`OlistBusinessAnalysis.core`) into the separate `OlistEnterpriseDW.dw` schema. Source writes are prohibited. The source SQL DDL and analytical modules in [SQL Business Analysis](https://github.com/rahulm7-code/sql-business-analysis) are the reference for business keys, eligibility and metric semantics.

Use a fact constellation with three facts, conformed dimensions and single-direction dimension-to-fact filters in Power BI. Do not directly relate raw facts to one another. Detailed column-level mappings, SQL types, indexes and physical constraints are subsequent design artifacts.

## 2. Fact grain and business keys

| Fact | Grain | Unique business key | Expected full-snapshot rows |
| --- | --- | --- | ---: |
| `dw.fact_order` | One order, including non-delivered statuses | `order_id` | 99,441 |
| `dw.fact_order_item` | One order-item record | `order_id`, `order_item_id` | 112,650 |
| `dw.fact_payment` | One payment record | `order_id`, `payment_sequential` | 103,886 |

Retain all source facts regardless of status; use explicit eligibility filters for KPIs. Reject or account for any blocking key-integrity violations rather than silently dropping rows. Preserve source order IDs in all three facts as degenerate identifiers for drill-through, reconciliation and explicitly scoped order-set calculations. They are not direct Power BI fact-to-fact relationships.

### Fact content

| Fact | Main attributes and measures |
| --- | --- |
| `fact_order` | Customer, purchase date, order status; original purchase, approval, carrier handoff, customer delivery and estimated delivery timestamps; eligible delivery days, days vs estimate, on-time flag and delivery segment; latest review ID/score/timestamps; order-level shipping-breach flag |
| `fact_order_item` | Customer, purchase date, order status, product, seller; item price, freight, shipping-limit timestamp, item shipping-breach flag; eligible straight-line distance if implemented for geographic analysis |
| `fact_payment` | Customer, purchase date, order status, payment method; payment value and installment count |

Use SQL exact decimal types for financial values, preserving source precision (source `DECIMAL(12,2)`). Amounts belong to their native facts. Do not copy order totals into each item or payment row. Null or ineligible derived measures remain null, not zero. Retain source fields needed to reproduce KPI rules; final physical columns are specified in mapping.

## 3. Dimensions and identity

| Dimension | Grain / natural key | Main descriptive attributes | Key strategy |
| --- | --- | --- | --- |
| `dim_date` | One calendar day / date | Year, quarter, month, day, month sort | Integer YYYYMMDD date key |
| `dim_customer` | One source customer record / `customer_id` | `customer_unique_id`, ZIP, city, state, representative coordinates | Integer surrogate key; unique natural key |
| `dim_product` | One product / `product_id` | Original and English category, available product attributes | Integer surrogate key; unique natural key |
| `dim_seller` | One seller / `seller_id` | ZIP, city, state, representative coordinates | Integer surrogate key; unique natural key |
| `dim_payment_method` | One payment type / `payment_type` | Method label, unknown/unclassified handling | Integer surrogate key; unique normalized natural key |
| `dim_order_status` | One status / `order_status` | Order lifecycle status | Integer surrogate key; unique natural key |

`customer_id` represents the order-associated customer record, not necessarily a distinct person. Preserve the associated geography at that grain and retain `customer_unique_id` for repeat and distinct-customer measures. Do not collapse different locations to a single arbitrary record per stable customer identity. Distinct counts and cohorts use the stable identity. State-level first-purchase cohort analysis follows the original source SQL rather than summing state-level distinct counts.

Category translation and ZIP representative coordinates are incorporated into product, customer and seller dimensions respectively using source key-preserving lookups. Missing translations or coordinates must not remove facts. Retain original category and geographic fields. Missing payment method can map to an explicitly labeled unknown member; source `not_defined` remains distinguishable. Reserve key 0 for documented unknown non-date dimension members where permitted; required source key violations are blocking, not automatically masked. Date keys for absent optional timestamps remain null.

### Slowly changing dimensions

Use Type 1 for the initial historical-snapshot implementation: maintain one row per natural key and update descriptive attributes in place while retaining the surrogate key. Olist does not provide reliable dimension change history. A Type 2 demonstration is optional only if justified and explicitly synthetic; do not claim historical tracking from the static source.

## 4. Relationship and date-role design

| Dimension | Order fact | Item fact | Payment fact |
| --- | --- | --- | --- |
| Date (purchase) | Yes | Yes | Yes |
| Customer | Yes | Yes | Yes |
| Order status | Yes | Yes | Yes |
| Product | No | Yes | No |
| Seller | No | Yes | No |
| Payment method | No | No | Yes |

All listed relationships are one-to-many from dimension to fact, with single-direction filtering. Customer, status and purchase date are inherited by item and payment facts through their parent order during ETL. Default reporting date is purchase date. Generate a continuous calendar from 2016-01-01 through 2020-12-31 inclusive (1,827 rows), covering the locally verified lifecycle range. The latest shipping-limit date is 2020-04-09; preserve it and investigate outliers through data quality checks. Preserve the original timestamps; additional date roles (approval, carrier handoff, delivery, estimate, shipping limit, review) use explicit inactive relationships or role-playing dimensions if reporting requires them. Do not invent a payment timestamp; source payments inherit order purchase date.

## 5. Analytical rules to preserve

| Metric | Grain and rule |
| --- | --- |
| Delivered merchandise revenue / freight | Sum item price / freight only for delivered orders. |
| Delivered order count | Count order fact rows with delivered status. Product/seller-scoped order counts must use distinct delivered order IDs from item fact or an explicitly scoped order-set measure. |
| Average order value | Delivered merchandise value / delivered order count, using consistent filter context. |
| Delivery duration / on-time | Reproduce `analytics.delivery_performance` in `sql/07_fulfillment_analysis.sql`: delivered orders with non-null delivery and estimate dates; compare calendar dates; preserve the original eligibility and separately flag anomalies. Do not silently exclude negative durations from baseline metrics. |
| Latest review | Rank within order by `review_answer_timestamp DESC`, `review_creation_date DESC`, `review_row_id DESC`, select rank 1. Order-level experience baseline uses delivered orders with timing and the selected review; review denominators follow the exact source KPI query. |
| Shipping-limit breach | Item-level carrier handoff later than item shipping-limit timestamp; order-level flag uses MAX of eligible item flags, matching `sql/11_kpi_summary.sql`. Missing carrier timestamp or no eligible items is not a non-breach. Other source analyses using maximum deadline are distinct definitions and must not be conflated. |
| Repeat customers | Stable `customer_unique_id`; delivered order scope; order by purchase timestamp and order ID. For 90-day cohorts use the original observation-window logic, not an arbitrary report end date. |
| Geographic metrics | Reuse core ZIP representatives and source geographic plausibility filters; straight-line distance is not route distance. |
| Payments | Sum payment value at payment grain; do not equate it with merchandise value. Retain anomaly flags and original values. |

A product, seller or payment-method slicer does not automatically filter all facts. Limit page/visual interactions to supported grains or implement and test an explicit order-set measure. Avoid bidirectional filters as a shortcut. Order-level review or delivery analysis by product category needs distinct eligible orders within each category; category subtotals may not be additive. Customer retention needs explicitly defined cohort/date-filter semantics; validate against the existing SQL before publishing DAX.

## 6. Loading and quality behavior

- Extract the nine relational core tables into target staging, preserving source values and counts; transform into facts and dimensions in the target only.
- Load shared dimensions before facts. Retain source business keys; enforce unique keys at each fact grain and check dimension key resolution.
- Full-load replay must preserve the population and KPI values; incremental replay must not duplicate business keys. Choose transaction and key-maintenance mechanics during ETL design.
- Historical incremental simulation partitions orders by purchase timestamp; associated items, payments and selected reviews follow the same order cohort. This is replay of a static snapshot including final observed lifecycle information, not real change capture or point-in-time event history.
- Preserve all source reviews in staging, select one per order for the order fact and reconcile selection separately. Preserve source anomalies and record rules/disposition in `dq`; maintain run logs in `audit`.
- Separate source-to-staging counts from transformed warehouse counts. Verify exact full-snapshot delivered orders (96,478), merchandise value (13,221,498.11) and freight value (2,198,275.64).

## 7. Verification and remaining design decisions

Source schema reference: [`sql/01_create_tables.sql`](https://github.com/rahulm7-code/sql-business-analysis/blob/main/sql/01_create_tables.sql). Analytical references: [`sql/06_customer_analysis.sql`](https://github.com/rahulm7-code/sql-business-analysis/blob/main/sql/06_customer_analysis.sql), [`sql/07_fulfillment_analysis.sql`](https://github.com/rahulm7-code/sql-business-analysis/blob/main/sql/07_fulfillment_analysis.sql), [`sql/10_geography_analysis.sql`](https://github.com/rahulm7-code/sql-business-analysis/blob/main/sql/10_geography_analysis.sql), [`sql/11_kpi_summary.sql`](https://github.com/rahulm7-code/sql-business-analysis/blob/main/sql/11_kpi_summary.sql).

Local source validation passed using [`tests/validate_source_design.sql`](../tests/validate_source_design.sql): 54 expected and actual columns, no metadata differences, no duplicate groups across ten tested keys and no orphans across six required relationships. The source contains 99,441 customer records representing 96,096 stable identities and 99,224 reviews for 98,673 orders (551 additional reviews). Purchase dates span 2016-09-04 to 2018-10-17. All lifecycle dates fit within the specified calendar. See [source-to-target mapping](source_to_target_mapping.md) and [logical schema](../diagrams/star_schema.mmd) for the initial column and relationship contracts. Mermaid rendering and physical SQL/ETL acceptance testing remain pending. Microsoft Fabric access remains unverified. No physical warehouse or Power BI model has been implemented.
