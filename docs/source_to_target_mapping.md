# Enterprise BI & Cloud Analytics — Source-to-Target Mapping

**Status:** Initial physical mapping baseline; local source validation passed; no warehouse objects have been created. References: [requirements](requirements.md), [dimensional model](dimensional_model.md), and [logical star schema](../diagrams/star_schema.mmd).

## 1. Source and staging contract

Read `OlistBusinessAnalysis.core` and write only to `OlistEnterpriseDW`. Each of the nine source tables is copied to the same-named `stg` table in the target with all source columns, source SQL types and nullability preserved. Preserve source `review_row_id` as a supplied BIGINT, not a new IDENTITY in staging. Source constraints and indexes are not copied blindly: landing must permit quality checks before publication. Staging load/run metadata, if required, is separate from source columns.

| Source core / target stg table | Business key | Full snapshot rows |
| --- | --- | ---: |
| customers | customer_id | 99441 |
| orders | order_id | 99441 |
| order_items | order_id, order_item_id | 112650 |
| order_payments | order_id, payment_sequential | 103886 |
| order_reviews | review_row_id; unique (review_id, order_id) | 99224 |
| products | product_id | 32951 |
| sellers | seller_id | 3095 |
| geolocation_zip | geolocation_zip_code_prefix | 19015 |
| product_category_translation | product_category_name | 71 |

Use explicit column lists for extraction and insertion. Reconcile every staging table to its extracted batch, including original nulls and anomalous values. Do not use the raw geolocation CSV or raw review CSV in place of the established core representations.

## 2. Shared conventions

All mappings below refer to target `stg` inputs unless specified otherwise. `NN` = NOT NULL; `NULL` = nullable. Non-date surrogate keys are INT, maintained by natural key (Type 1). Reserve key 0 for the permitted unknown payment method; required customer/product/seller/status keys must resolve or block publication. Do not add fictitious customer, product or seller rows merely to conceal broken keys. Calendar date keys are INT YYYYMMDD. Purchase date is the active reporting role; original timestamps are retained for other date roles. Additional inactive date relationships can be introduced during reporting design if necessary.

For full loads, load dimensions before facts. For simulated incremental loads, select order cohorts by half-open purchase timestamp intervals `[start, end)` and include associated customers, items, payments and reviews for those orders; shared reference dimensions may be loaded in full. Use all related records from the fixed historical snapshot, not simulated event availability. Exact transaction and upsert mechanics will be defined with ETL implementation.

## 3. Dimension mappings

### dw.dim_date — one calendar day

| Target column | SQL type | Nullability | Source / transformation |
| --- | --- | --- | --- |
| date_key | INT | NN | YYYYMMDD integer; primary key |
| calendar_date | DATE | NN | Unique date, continuous range |
| calendar_year | SMALLINT | NN | YEAR(calendar_date) |
| calendar_quarter | TINYINT | NN | DATEPART(QUARTER, calendar_date) |
| month_number | TINYINT | NN | MONTH(calendar_date) |
| day_of_month | TINYINT | NN | DAY(calendar_date) |
| month_name | VARCHAR(15) | NN | Explicit English month name, independent of session language |
| year_month_key | INT | NN | YYYYMM integer for chronological sorting |

Generate full calendar years covering the min/max of purchase, approval, carrier handoff, delivery, estimated delivery, shipping-limit and review creation/answer timestamps (ignore NULL). Local validation confirmed purchase range 2016-09-04 to 2018-10-17 and latest lifecycle date 2020-04-09 (shipping limit). Generate 2016-01-01 through 2020-12-31 inclusive: 1,827 calendar rows. Preserve outlying shipping-limit dates for DQ investigation. No artificial date is assigned to missing optional timestamps.

### dw.dim_customer — one source customer record

| Target column | SQL type | Nullability | Source / transformation |
| --- | --- | --- | --- |
| customer_key | INT | NN | Surrogate PK |
| customer_id | VARCHAR(50) | NN | customers.customer_id; unique |
| customer_unique_id | VARCHAR(50) | NN | customers.customer_unique_id; stable identity for retention |
| customer_zip_code_prefix | INT | NULL | customers.customer_zip_code_prefix |
| customer_city | VARCHAR(100) | NULL | customers.customer_city |
| customer_state | CHAR(2) | NULL | customers.customer_state |
| representative_latitude | DECIMAL(10,7) | NULL | geolocation_zip.representative_latitude |
| representative_longitude | DECIMAL(10,7) | NULL | geolocation_zip.representative_longitude |

Left join ZIP representative on matching ZIP prefix; do not substitute geographic names for original customer attributes. Full snapshot: 99,441 customer dimension records, 96,096 distinct stable identities. Retain original ZIP even when representative coordinates are unavailable.

### dw.dim_product — one product

| Target column | SQL type | Nullability | Source / transformation |
| --- | --- | --- | --- |
| product_key | INT | NN | Surrogate PK |
| product_id | VARCHAR(50) | NN | products.product_id; unique |
| product_category_name | VARCHAR(100) | NULL | products.product_category_name |
| product_category_name_english | VARCHAR(100) | NULL | product_category_translation.product_category_name_english |
| product_name_length | INT | NULL | products.product_name_length |
| product_description_length | INT | NULL | products.product_description_length |
| product_photos_qty | INT | NULL | products.product_photos_qty |
| product_weight_g | DECIMAL(12,2) | NULL | products.product_weight_g |
| product_length_cm | DECIMAL(12,2) | NULL | products.product_length_cm |
| product_height_cm | DECIMAL(12,2) | NULL | products.product_height_cm |
| product_width_cm | DECIMAL(12,2) | NULL | products.product_width_cm |

Left join category translation by the original category name; keep missing/untranslated categories and distinguish them from actual translated categories in reports. Full snapshot: 32,951 product rows.

### dw.dim_seller — one seller

| Target column | SQL type | Nullability | Source / transformation |
| --- | --- | --- | --- |
| seller_key | INT | NN | Surrogate PK |
| seller_id | VARCHAR(50) | NN | sellers.seller_id; unique |
| seller_zip_code_prefix | INT | NULL | sellers.seller_zip_code_prefix |
| seller_city | VARCHAR(100) | NULL | sellers.seller_city |
| seller_state | CHAR(2) | NULL | sellers.seller_state |
| representative_latitude | DECIMAL(10,7) | NULL | geolocation_zip.representative_latitude |
| representative_longitude | DECIMAL(10,7) | NULL | geolocation_zip.representative_longitude |

Left join ZIP representative by seller ZIP. Full snapshot: 3,095 seller rows.

### dw.dim_order_status — one order status

| Target column | SQL type | Nullability | Source / transformation |
| --- | --- | --- | --- |
| order_status_key | INT | NN | Surrogate PK |
| order_status | VARCHAR(30) | NN | Distinct orders.order_status; unique |

Verified statuses: approved (2), canceled (625), created (5), delivered (96478), invoiced (314), processing (301), shipped (1107), unavailable (609). Keep source status codes unchanged; no missing status was observed.

### dw.dim_payment_method — one payment method

| Target column | SQL type | Nullability | Source / transformation |
| --- | --- | --- | --- |
| payment_method_key | INT | NN | Surrogate PK; 0 for missing method |
| payment_type | VARCHAR(30) | NULL | Distinct normalized source order_payments.payment_type; NULL reserved for unknown row |
| payment_method_label | VARCHAR(50) | NN | Human-readable label; Unknown for key 0 |

Trim surrounding whitespace and normalize case; missing/blank maps to key 0. A filtered unique index on non-null payment_type, plus a constraint reserving NULL for key 0, can enforce one member per method. Preserve `not_defined` as a distinct source category (label Not defined). Verified: boleto (19784), credit_card (76795), debit_card (1529), not_defined (3), voucher (5775). Expected 6 members including the reserved unknown row; no source record currently maps to it. Original payment_type retained in staging for audit.

## 4. Fact mappings

### Shared fact keys

| Target column | SQL type | Nullability | Source / transformation |
| --- | --- | --- | --- |
| order_id | VARCHAR(50) | NN | Original order identifier; order fact PK, part of composite keys in item/payment facts |
| customer_key | INT | NN | orders.customer_id -> dim_customer.customer_id |
| purchase_date_key | INT | NN | Date of orders.order_purchase_timestamp -> dim_date.calendar_date |
| order_status_key | INT | NN | orders.order_status -> dim_order_status.order_status |

For item and payment facts, join the parent order on order_id before resolving these keys. Retain every source fact, including non-delivered orders. Foreign keys reference dimensions; no direct fact-to-fact semantic relationships.

### dw.fact_order — one order

Include the shared keys above, plus:

| Target column | SQL type | Nullability | Source / transformation |
| --- | --- | --- | --- |
| order_purchase_timestamp | DATETIME2(0) | NN | orders.order_purchase_timestamp |
| order_approved_at | DATETIME2(0) | NULL | orders.order_approved_at |
| order_delivered_carrier_date | DATETIME2(0) | NULL | orders.order_delivered_carrier_date |
| order_delivered_customer_date | DATETIME2(0) | NULL | orders.order_delivered_customer_date |
| order_estimated_delivery_date | DATETIME2(0) | NN | orders.order_estimated_delivery_date |
| delivery_days | INT | NULL | Eligible orders: DATEDIFF(DAY, purchase date, delivery date) |
| days_vs_estimate | INT | NULL | Eligible orders: DATEDIFF(DAY, estimated date, actual delivery date) |
| on_time_flag | BIT | NULL | Eligible orders: 1 if actual delivery date <= estimated date, else 0 |
| delivery_segment | VARCHAR(20) | NULL | Eligible: Early, On Time, 1-3 Days Late, 4-7 Days Late, 8+ Days Late |
| latest_review_id | VARCHAR(50) | NULL | Selected review.review_id |
| latest_review_score | TINYINT | NULL | Selected review.review_score; valid 1 through 5 |
| latest_review_creation_date | DATETIME2(0) | NULL | Selected review.review_creation_date |
| latest_review_answer_timestamp | DATETIME2(0) | NULL | Selected review.review_answer_timestamp |
| any_shipping_limit_breach | BIT | NULL | MAX of eligible per-item breach flags, evaluated before joining to order grain |

Delivery eligibility matches original `analytics.delivery_performance`: delivered status and non-null actual and estimated dates. Compare calendar dates (not time-of-day); preserve any source timing anomaly for DQ reporting. Rank reviews by answer timestamp DESC, creation date DESC, review_row_id DESC within order; select rank 1 by left join, preserving orders without reviews. Latest review is retained for all orders; reporting applies delivered/timing eligibility. For shipping breach, use eligible delivered orders with carrier timestamp and item rows; any carrier handoff strictly later than its item shipping limit yields 1. No eligible items yields NULL, not zero. This follows `sql/11_kpi_summary.sql`, not the distinct maximum-deadline analysis in `sql/07_fulfillment_analysis.sql`.

PK: order_id. Expected full load: 99,441 rows.

### dw.fact_order_item — one order-item record

Include shared keys, plus:

| Target column | SQL type | Nullability | Source / transformation |
| --- | --- | --- | --- |
| order_item_id | INT | NN | order_items.order_item_id |
| product_key | INT | NN | order_items.product_id -> dim_product.product_id |
| seller_key | INT | NN | order_items.seller_id -> dim_seller.seller_id |
| shipping_limit_date | DATETIME2(0) | NN | order_items.shipping_limit_date |
| price | DECIMAL(12,2) | NN | order_items.price unchanged |
| freight_value | DECIMAL(12,2) | NN | order_items.freight_value unchanged |
| shipping_limit_breach_flag | BIT | NULL | Eligible delivered order with timing and carrier handoff: handoff > item shipping_limit_date; else 0; NULL if ineligible |

PK: (order_id, order_item_id). Count rows for items sold; no separate source quantity column. Monetary values remain in source currency units; aggregate with exact decimal precision. Geographic analysis can use dimension coordinates; if distance is implemented, reproduce the original straight-line distance and geographic filters rather than estimating a travel route. Expected full load: 112,650 rows.

### dw.fact_payment — one payment record

Include shared keys, plus:

| Target column | SQL type | Nullability | Source / transformation |
| --- | --- | --- | --- |
| payment_sequential | INT | NN | order_payments.payment_sequential |
| payment_method_key | INT | NN | Resolve normalized payment_type to dim_payment_method; key 0 for missing/blank |
| payment_installments | INT | NULL | order_payments.payment_installments unchanged |
| payment_value | DECIMAL(12,2) | NULL | order_payments.payment_value unchanged |

PK: (order_id, payment_sequential). Preserve anomalous payment values and installments; log separately in DQ. No payment event timestamp is available; purchase date is inherited from parent order. Expected full load: 103,886 rows.

## 5. Cross-grain KPI and semantic controls

| Metric | Fact / validation rule |
| --- | --- |
| Delivered orders | fact_order, delivered status, count rows = 96478 |
| Delivered merchandise revenue | fact_order_item, delivered status, SUM(price) = 13221498.11 |
| Delivered freight | fact_order_item, delivered status, SUM(freight_value) = 2198275.64 |
| AOV | Delivered item revenue / delivered order count in matching scope; under product/seller filters use distinct delivered order IDs from item fact |
| On-time delivery | Sum on_time_flag / count non-null on_time_flag; date eligibility above |
| Average delivery days | Average non-null delivery_days; original anomaly policy maintained |
| Review score / low review rate | Eligible delivered orders with timing and selected review; exclude missing review from score denominator |
| Repeat purchase | Distinct customer_unique_id with at least two delivered orders, divided by identities with at least one; apply original observation-window rules for 90-day cohort |
| Payment method share | Sum payment_value by method at payment grain using original analysis scope; distinguish count-based share |
| Shipping breach | Order-level MAX of eligible flags; compare breach groups with non-null delivery timing |

Shared date, customer and status dimensions filter all facts independently. Product/seller filter item facts, payment method filters payment facts. Use explicit order-set measures or page restrictions where a visual needs cross-grain filtering; no direct fact-to-fact joins or bidirectional shortcuts. Do not copy order-level totals onto individual item/payment rows.

## 6. Operational and data quality mapping contracts

The `audit` and `dq` schemas are reserved for implementation metadata, not business facts. Detailed physical log columns and transaction/retry semantics will be established in the warehouse/ETL design, using these minimum contracts:

- ETL run: run identifier, load mode and batch scope, start/end timestamps, status, failure detail.
- Stage/task count: run identifier, entity/stage, extracted/loaded/rejected counts and status.
- DQ issue: run identifier, rule ID, source entity and business key, severity, observed issue and disposition.
- Reconciliation: run identifier, metric/entity, source count or exact decimal value, target result, variance and pass/fail status.

Blocking issues include missing required keys, duplicate fact keys and unresolved required dimension links. Source anomalies (e.g., timestamp sequence, missing delivery dates, payment values/installments, untranslated categories) remain visible and receive documented dispositions; never silently overwrite the source to make a test pass. Review reduction from 99,224 source rows to 98,673 selected rows (one per reviewed order; 551 additional review records) is intentional and must be separately reconciled for the full snapshot. ZIP and category left joins must not multiply dimension rows.

## 7. Design verification and references

Local source validation against [source DDL](https://github.com/rahulm7-code/sql-business-analysis/blob/main/sql/01_create_tables.sql) passed: 54/54 columns, zero metadata differences, zero duplicate groups across ten tested keys, and zero orphans across six required relationships. Date extremes and review cardinality were verified; actual ranked review selection and KPI eligibility will be tested during ETL and reconciliation. See [`tests/validate_source_design.sql`](../tests/validate_source_design.sql). The Mermaid diagram is a logical subset of columns and displays active purchase-date relationships only. The mapping is the proposed column contract for initial dimensions and facts; any additions require an explicit mapping update. SQL DDL, staging/audit/dq physical definitions, ETL tests and Power BI measures are pending.

Reference SQL: [customer analysis](https://github.com/rahulm7-code/sql-business-analysis/blob/main/sql/06_customer_analysis.sql), [fulfillment](https://github.com/rahulm7-code/sql-business-analysis/blob/main/sql/07_fulfillment_analysis.sql), [payment analysis](https://github.com/rahulm7-code/sql-business-analysis/blob/main/sql/08_payment_analysis.sql), [geography](https://github.com/rahulm7-code/sql-business-analysis/blob/main/sql/10_geography_analysis.sql), [executive KPI summary](https://github.com/rahulm7-code/sql-business-analysis/blob/main/sql/11_kpi_summary.sql).
