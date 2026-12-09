# Project 4 — Enterprise Business Intelligence & Cloud Analytics

## Project Status

- Started: December 2026
- Status: In development
- Portfolio: Professional Portfolio 2026–2027
- Current phase: Phase 4 — Steps 4.1–4.10 locally verified; final milestone publication pending. Next: Phase 5 — Power BI & DAX.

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
- Phase 3 warehouse milestone: Verified (`f781aa8`); remote commit, checkpoint and selected SQL definitions inspected; user reported clean working tree.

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
- Design artifacts published and verified on GitHub; Mermaid visual rendering remains unverified. Physical pre-ETL and post-load ETL acceptance have passed (see below).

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
- Seeded 1,827 continuous calendar rows (2016-01-01 through 2020-12-31) and payment-method key 0 (`NULL`, `Unknown`). At the Phase 3 milestone, no business data had been loaded. Pre- and post-test total: 1,828 rows. Phase 4 subsequently populated the warehouse.
- Eight behavioral tests passed: valid fact insertion; duplicate fact key rejection; invalid customer reference rejection; invalid review score rejection; exact reconciliation PASS; mismatch reconciliation FAIL; negative tolerance rejection; synthetic test rollback. Identity counters can advance on rollback; gaps are acceptable.
- Repeat runs for scripts 01–04 verified from supplied logs. Initial audit and seed executions passed; separate repeat-run logs for 05–06 were not pasted (expected outputs were reported). Final integrated acceptance passed.
- Troubleshooting: error 468 resolved by `kc.type COLLATE DATABASE_DEFAULT = k.key_type` in `sql/03_create_dimensions.sql`. Error 1934 resolved by setting QUOTED_IDENTIFIER, ANSI_NULLS, ANSI_PADDING, ANSI_WARNINGS, ARITHABORT and CONCAT_NULL_YIELDS_NULL ON, NUMERIC_ROUNDABORT OFF in `sql/05_create_audit_dq.sql`. Apply the relevant session settings in future Python writer connections and SQL scripts.
- Acceptance command: `sqlcmd -S .\SQLEXPRESS -E -C -d OlistEnterpriseDW -b -i tests\validate_warehouse.sql -W`. This is a **pre-ETL-only** test: it expects all business and operational tables empty and only the seed rows present; do not use it as a post-load acceptance test.
- Phase 3 implementation files and acceptance test published. The Phase 2 design documents remain the logical design baseline; their historical status statements predate implementation.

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
- [x] Phase 3 milestone commit and push verified
- [x] Step 4.1: ETL configuration, connection checks and local unit tests verified
- [x] Step 4.2: Source extraction live verification
- [x] Step 4.3: Full staging refresh and replay verified
- [x] Step 4.4: Staging quality rule evaluation and rollback-protected injection tests
- [x] Step 4.5: Type 1 dimension load, replay and synthetic update verification
- [x] Step 4.6: Fact load, replay and synthetic update verification
- [x] Step 4.7: Integrated ETL and durable failure/recovery evidence
- [x] Step 4.8: 34 executive KPIs and integrated mismatch test
- [x] Step 4.9: Historical cohort replay and missing-fact restoration
- [x] ETL implementation
- [x] Data quality automation
- [x] Incremental loading (historical replay only)
- [x] Step 4.10: Post-load acceptance (113/113 unit tests and live acceptance passed)
- [ ] Phase 4 milestone commit and push verified
- [ ] Power BI implementation
- [ ] Cloud access and deployment
- [ ] Testing and documentation
- [ ] Final GitHub publication
- [ ] Resume and interview preparation

## Phase 4: ETL implementation plan (historical)

The step-by-step design and results below are chronological records. Statements of pending implementation describe the state at the time of that step; the final verified status is in the Phase 4.10 results.

- Use Python/pyodbc orchestration with explicit column lists, native Decimal values, and set-based SQL transformations; Pandas for profiling where useful.
- Configuration: tracked `config/settings.example.json`, optional ignored `config/settings.local.json`; Windows authentication, encrypted connection and local certificate trust only for development. Guard exact database contexts; no source writes by application policy (not enforced by database grants).
- Connections: source reads with autocommit; target business operations explicitly commit or roll back. Use separate operational logging transactions later, so business rollback does not erase failure evidence. Set required SQL Server session options, including the previous QUOTED_IDENTIFIER correction.
- Process one run at a time against the shared staging area. Establish transactional publication and audit/reconciliation lifecycle before adding load orchestration; do not mark successful runs before validated publication. Test recovery and replay.
- Planned order: 4.1 configuration/connectivity, 4.2 source extraction, 4.3 staging loads, 4.4 DQ rules, 4.5 dimensions, 4.6 facts, 4.7 orchestration/audit/recovery, 4.8 reconciliation, 4.9 incremental replay, 4.10 acceptance tests.

## Verified Phase 4.1 results

- Local unittest: 10/10 passed; live source and target connections passed.
- Source orders: 99,441; target schemas: 4; tables: 22; calendar rows: 1,827; order fact rows: 0.
- Source autocommit True; target autocommit False; required session options verified.
- Step 4.2 prepared: fixed nine-table / 54-column contract, read-only batched extraction and baseline verification CLI. No target writes. Static snapshot assumed; no transactional snapshot consistency guarantee across tables.

## Verified Phase 4.2 results

- Local unit tests: 21/21 passed (10 configuration/connectivity and 11 extraction tests).
- Live source extraction: 9/9 tables, 54 columns, 569,774 records, 289 batches at configured batch size 2,000; all individual table counts matched the fixed source baseline.
- Measured extraction time: 2.19 seconds (roughly 260,171 rows/second); this excludes insertion and transformations and is not a production SLA.
- Native Decimal, datetime, Unicode and NULL preservation covered by offline tests. No target business writes performed in Step 4.2.

## Step 4.3 implementation decisions

- `src/staging.py` implements full staging refresh using the existing extraction module and source contract; `src/load_staging.py` is its CLI.
- Explicit parameterized inserts, standard pyodbc executemany (no fast array binding initially), existing batch size, separate guarded connections. Delete and replace only the nine target staging tables inside one transaction; dimensions, facts and audit/DQ tables are not modified.
- Verify baseline counts before writes, extracted and staged counts per table, and exact all-status item price, freight and payment totals. Recheck source counts and totals before commit. Roll back on pre-commit failure. A commit communication failure can leave an uncertain outcome; inspect and replay if needed.
- Single writer and fixed historical snapshot assumptions remain. Count and total comparisons are not proof of row-level equivalence or cross-table transactional snapshot consistency. Operational logging and integrated publication remain future work.
- 32 cumulative offline tests passed in preparation (including 11 new mock staging tests); actual SQL Server loading and replay are now verified (see below); live staging-loader failure recovery remains pending.
- Do not rerun pre-ETL physical acceptance after staging contains data; it expects only 1,828 seed rows. Do not commit intermediate download ZIPs.

## Verified Phase 4.3 results

- Two live full staging refreshes committed successfully; each loaded 569,774 rows across 9 tables and 289 batches. All source/extracted/staged counts matched.
- All-status exact totals matched on both runs: item price 13,591,643.70; item freight 2,251,909.54; payment value 16,008,872.12.
- Measured elapsed times: 73.47 and 70.89 seconds (mean 72.18 seconds; approximately 7,894 rows/second). No production SLA claim.
- The 32 tests were subsequently verified in the 41-test and 52-test local suites. Successful replay is not proof of failed-load recovery or full row-level equivalence.

## Step 4.4 implementation decisions

- `src/quality.py`: fixed 43-rule registry (26 blocking, 17 warning), read-only evaluation against target staging; findings contain rule ID, entity, business key, severity, issue description and disposition compatible with the planned DQ logging contract.
- Blocking checks: ten duplicate key groups, six required parent relationships, eight required text-key/status checks, purchase calendar resolution and review score validity. Warning rules retain source timing, payment, item, category and geographic anomalies; the 365-day shipping-limit threshold is a review heuristic, not a source business SLA.
- Duplicate rules count violating key groups; other rules count matching rows. Totals can overlap across rules, not distinct bad records. Findings currently remain in memory; durable audit/DQ logging and transactional publication gate are pending Step 4.7. This is not yet an enforced guard on independent future loading scripts.
- `src/check_quality.py` checks the fixed full-snapshot counts before evaluation, returns nonzero on blocking findings and supports `--self-test`: inject a duplicate customer and a negative payment inside a dedicated target transaction, then roll back; verify counts, exact financial totals and findings restored. No source writes; no concurrent writers. No persistent test records or DQ records expected.
- 41 cumulative offline tests passed in preparation (9 additional tests); compilation passed. Local SQL Server rule execution and injection test are pending. Business facts have not been loaded.

## Verified Phase 4.4 results

- Local cumulative unit tests: 41/41 passed, including all staging and quality tests.
- Full staging baseline verified; 43/43 rules evaluated, zero blocking findings and 1,128 warning rule hits (not distinct records).
- Warnings: missing product category 610; untranslated category 13; missing customer ZIP representative 278; missing seller ZIP representative 7; missing or implausible ZIP coordinates 8; missing actual delivery on delivered order 8; carrier handoff before purchase 166; delivery before carrier handoff 23; shipping-limit heuristic 4; missing/nonpositive payment 9; missing/nonpositive installments 2. Other rules returned zero.
- Live synthetic duplicate customer detected as blocking; negative payment detected as warning; rollback restored staging counts, financial totals and DQ findings. No persistent DQ records yet; logging and publication integration remain pending.

## Step 4.5 implementation decisions

- New `src/dimensions.py`, `src/load_dimensions.py`, `tests/test_dimensions.py`. Set-based Type 1 updates of changed attributes and inserts of new natural keys; no deletes or identity key updates. Calendar and key-0 unknown payment member retained. Customer and seller coordinates and category translations use left joins. Payment methods normalized; `not_defined` distinct from unknown.
- Standalone full-snapshot loader checks staging counts and all quality rules before writes. All five sourced dimensions are maintained in one transaction; apply_dimensions leaves transaction ownership to caller for later orchestration. Compare mapped attribute tuples in both directions using EXCEPT and verify exact expected population before committing. Text update comparisons use bytes to detect case/trailing-space changes; reconciliation uses SQL comparison semantics. Fixed snapshot and single writer assumptions remain; stale extra members cause full-snapshot reconciliation failure rather than deletion.
- Expected counts: date 1,827; customer 99,441; product 32,951; seller 3,095; status 8; payment method 6 including unknown; total 137,328. Initial load expected 135,500 inserts; unchanged replay zero inserts/updates. No fact or audit writes. Type 1 synthetic product_name_length change tests surrogate-key stability and rolls back staging and dimension changes separately from the committed load.
- 52 cumulative tests passed locally (11 new); live SQL Server execution, replay and synthetic change tests verified below. No actual historical dimension-change feed; synthetic test is explicitly simulated. Fabric access remains unverified.

## Verified Phase 4.5 results

- Local cumulative tests: 52/52 passed. Quality gate: 0 blocking findings, 1,128 warning rule hits.
- All six dimensions reconciled: date 1,827; customer 99,441; product 32,951; seller 3,095; order status 8; payment method 6. Total 137,328 rows.
- Initial load inserted 135,500 new rows, updated 0; elapsed 9.15 seconds. Replay inserted 0, updated 0; elapsed 6.44 seconds.
- Synthetic Type 1 attribute change preserved the surrogate key; rollback restored original values. This was a simulated change, not an observed historical change.
- Working tree matches expected files; Phase 4 implementation is not yet published. No fact business rows loaded before Step 4.6.

## Step 4.6 implementation decisions

- New `src/facts.py`, `src/load_facts.py` and `tests/test_facts.py`. All three facts maintain independent grains; fixed snapshot counts are 99,441 orders, 112,650 items, 103,886 payments (315,977 total).
- Shared customer, purchase-date and status keys resolved from parent order. Product/seller keys resolved at item grain; normalized payment method resolved at payment grain, missing/blank only maps to key 0. Unresolved keys or projection count mismatch block the load. Preserve non-delivered orders, nullable fields and source monetary values.
- Order calculations use calendar-day differences and eligible delivered orders with actual and estimated delivery dates. Rank reviews by answer timestamp, creation date and review_row_id descending; use only rank 1. Aggregate eligible per-item shipping breach at order grain before joining; ineligible flags remain NULL. Preserve source anomalies.
- Set-based SQL materializes expected rows in local temporary tables, enforces unique keys, updates changed non-key values and inserts missing keys. No fact deletion; stale extra rows cause reconciliation failure. Compare mapped rows both directions using EXCEPT under SQL comparison semantics. All three facts commit together; apply_facts does not commit so future orchestration can own the transaction.
- Seven independent fixed-baseline comparisons: all-status price 13,591,643.70, freight 2,251,909.54, payments 16,008,872.12; delivered orders 96,478, delivered price 13,221,498.11, delivered freight 2,198,275.64; orders with selected review 98,673 (551 additional review rows remain in staging). These are initial controls, not comprehensive KPI reconciliation (Step 4.8).
- Standalone loader checks full staging counts and DQ rules before writes. `--self-test` requires unchanged replay and temporarily changes one positive payment installment count, validates the single fact update, then rolls back and verifies restoration. Source remains read-only. No operational log persistence yet; single-writer/static snapshot assumptions remain. A communication failure at commit may leave an uncertain result.
- 65 cumulative offline tests passed (13 new), compilation and package checks passed. Live SQL Server transformation, replay and synthetic update subsequently verified. Fabric access remains unverified.

## Verified Phase 4.6 results

- Local cumulative tests: 65/65 passed; zero blocking findings and 1,128 warning rule hits.
- Initial fact load: 315,977 inserts, 0 updates, 25.43 seconds. Order 99,441; item 112,650; payment 103,886.
- Unchanged replay: 0 inserts, 0 updates, 21.18 seconds. Synthetic payment installment update detected and rollback restored original values.
- Seven staging/fact/baseline checks passed on both runs: item price 13,591,643.70; freight 2,251,909.54; payment 16,008,872.12; delivered orders 96,478; delivered merchandise 13,221,498.11; delivered freight 2,198,275.64; orders with selected review 98,673.
- Populated layers: 569,774 staging + 137,328 dimension + 315,977 fact = 1,023,079 stored records, including source copies and derived records (not independent transactions). Operational tables are not yet populated by ETL. Working tree as expected; Phase 4 code not yet published.

## Step 4.7 implementation decisions

- New `src/audit.py`, `src/pipeline.py`, `src/run_etl.py`, `tests/test_pipeline.py`; modified `src/staging.py` and `tests/test_staging.py`. `refresh_staging(..., commit=False)` delegates transaction ownership to orchestration; default standalone behavior preserved.
- Full ETL uses three separate connections: source reads, one business transaction encompassing staging refresh, quality, dimension and fact transformations and reconciliation, and a separately committed audit connection. Five tasks: STAGING, QUALITY, DIMENSIONS, FACTS, RECONCILIATION. Task success means processing completed, not publication; run success is recorded only after the business commit returns. Task counts describe processing, not necessarily committed changes. Unattempted tasks are not created. Source read-only by application design.
- Persist each quality rule hit (rule ID, key, severity, disposition) in `dq.data_quality_issue`; expected normal run 1,128 warnings, 0 errors. Blocking errors stop publication. Persist 19 successful precommit comparisons: nine staging counts, three source-staging financial totals, seven staging-fact baseline metrics. Comparisons use values whose equality has already been checked; a failed comparison currently raises an error logged in the task/run, not a persisted mismatch row. Step 4.8 extends reconciliation. Precommit PASS does not imply publication.
- On precommit failure attempt rollback of all business changes, retain audit findings and mark attempted task/run failed. Commit communication failures are outcome UNKNOWN even after rollback attempt; inspect before retry. A postcommit audit-finalization failure can leave business committed and audit status uncertain; do not claim rollback. This is not a distributed atomic commit. A hard process crash can leave RUNNING records; automated stale-run recovery not implemented. Single writer and fixed historical snapshot required; do not run standalone loaders concurrently.
- `python -m src.run_etl` runs full ETL and independently checks persisted run/task/issue/reconciliation records. `--self-test` requires populated fixed baseline; inject one duplicate customer only after staging count validation, persist the blocking issue, verify FAILED run, roll back, compare staging counts/totals, DQ counts, dimensional/fact counts and seven metrics, then execute clean full recovery replay. Failed run intentionally retained, not a real production incident. This is a controlled quality failure, not proof of recovery from every kind of database failure or row-level equality. A successful recovery run should have no dimension/fact inserts or updates.
- 80 cumulative offline tests passed (13 new audit/orchestration tests plus 2 staging transaction-ownership tests). Compilation and ZIP integrity checked. Live SQL Server orchestration and self-test remain pending. Fabric access remains unverified.

## Verified Phase 4.7 results

- 80/80 local tests passed. Run 2 SUCCEEDED (102.19 seconds), run 3 intentional QUALITY failure and ROLLED_BACK, run 4 SUCCEEDED recovery (91.62 seconds). Both successful runs: 5 tasks, 1,128 warnings, 0 blocking errors, 19/19 reconciliations, zero dimension/fact inserts or updates. Failed run: 2 tasks, 1 blocking error, 1,128 warnings, 12/12 precommit staging reconciliations. Durable failure audit evidence, restored baseline and successful replay verified. Across these three runs: 12 tasks, 3,385 DQ rule-hit records, 50 reconciliations. Run IDs need not be contiguous or start at 1 (identity gaps possible); no claims about any other run. Git working files as expected; Phase 4 not yet published.

## Step 4.8 implementation decisions

- Added `src/reconciliation.py`, `src/check_reconciliation.py`, `tests/test_reconciliation.py`, `docs/kpi_reconciliation.md`; updated `src/pipeline.py`, `src/run_etl.py`, `tests/test_pipeline.py`. 34 distinct executive KPI comparisons based on original `sql/11_kpi_summary.sql` and its analytics views. Source uses core/analytics, target uses dw only. Commercial grain includes delivered orders with items, retention uses stable customer identity, fulfillment/review scope uses timing eligibility. Review delay and shipping cohorts preserve original denominators. Compare exact counts and original two-decimal report values, zero tolerance at report precision. No claim of unrounded equivalence or every original analysis.
- Standalone `python -m src.check_reconciliation` is read-only. Integrated full ETL persists 34 actual source and target pairs with scope SOURCE_WAREHOUSE_KPI_PRECOMMIT, checks equality before publication; successful new full run expected 53/53 precommit checks (19 previous + 34 new). Previous audit history remains unchanged. Missing metrics/SQL errors fail the run; earlier staging/fact mismatches still log errors without dedicated mismatch rows. Synthetic `--kpi-self-test` flips one on-time flag only inside transaction after the existing seven fact checks, asserts failed comparison persists (on_time_orders variance -1), rollback and restored KPI baseline. This is simulated, not a production incident. No concurrency or hard-crash guarantees added.
- 89 cumulative offline tests passed (8 new reconciliation tests plus 1 pipeline mismatch test). Compilation and packaging verified; live SQL Server comparisons and mismatch persistence still pending. Fabric access remains unverified.

## Verified Phase 4.8 results

- 89/89 local Python tests passed. Standalone reconciliation: all 34 executive KPI comparisons passed at original report precision, zero variance. Key results: eligible 90-day customers 75,320; repeat within 90 days 1,714; timing-eligible orders 96,470; on-time orders 89,936; 8+ days late 2,862; reviewed timing-eligible orders 95,824; review coverage 99.33%; breached shipping cohort 8,723 and within-limit cohort 87,746. All other original executive baseline values matched.
- Run 5 SUCCEEDED in 106.61 seconds; 5 tasks, 1,128 warnings, 0 blocking errors, 53/53 reconciliations, zero dimension/fact inserts or updates. Run 6 intentional RECONCILIATION failure; 32/34 KPI comparisons passed, on_time_orders 89,936 vs 89,935 (variance -1), shipping_breached_late_rate_pct 20.80 vs 20.81 (variance +0.01 percentage points). Durable mismatch records, publication blocked, original KPI baseline restored by rollback. No claim about unrounded values or every original analysis.
- Working files as expected; Phase 4 not yet published. The 1,023,079 business-layer stored-row baseline remains intact (plus operational records).

## Step 4.9 implementation decisions

- Added `src/incremental.py`, `src/run_incremental.py`, `tests/test_incremental.py`, `docs/incremental_replay.md`; extended `src/audit.py` with incremental run bounds and optional task entity, preserving existing full-run API. 13 new offline tests; 102 cumulative tests passed in the preparation environment, compilation passed. Live SQL Server execution pending.
- Historical replay on the populated fixed snapshot only, not initial partial loading or CDC. Half-open `[start,end)` purchase-date windows, midnight bounds, max 31 days; order-related items, payments and reviews follow parent order. Five reference staging tables remain unchanged; dimension changes block publication. The fixed cohort key set is derived from existing staging and validated against source rows. Four transactional staging tables refreshed only for cohort; facts use existing transformations scoped to same cohort. No outside-cohort fact writes. Full quality and KPI gates remain in place; SQL can scan more than cohort and speed improvement not guaranteed.
- Independent audit records use INCREMENTAL mode and batch bounds. Five tasks, 10 cohort comparisons (4 staging counts, 3 fact counts, 3 amounts), seven full fact metrics and 34 executive KPIs = 51 checks per successful incremental run. Global 1,128 warnings expected. Existing full-load mode unchanged (53 checks). Same failure and uncertain-commit limitations as full ETL.
- `--simulate-missing` removes only cohort facts inside the uncommitted business transaction and verifies exact restoration via inserts before commit. Failure rolls back all changes. No committed missing state and no original source modification. This is a synthetic restoration exercise, not real CDC or evidence of actual historical arrival order. Replay afterward must have zero inserts and updates. Reference snapshot, no concurrent writers and full baseline assumed. Live counts/times not yet known.

## Verified Phase 4.9 results

- 102/102 local Python tests passed. Three incremental runs succeeded: Run 7 January 2018, 7,269 orders, 8,208 items, 7,563 payments, 7,245 reviews, zero fact inserts/updates, 30.56 s; Run 8 February simulated missing facts, 6,728 orders, 7,672 items, 6,952 payments, 6,758 reviews, 21,352 fact inserts, zero updates, 31.75 s; Run 9 same February cohort, zero inserts/updates, 25.90 s. Each run had five tasks, 1,128 warning hits, 51/51 reconciliation checks.
- All 34 standalone executive KPIs matched after replay. Average observed incremental execution 29.40 s versus 106.61 s for full Run 5 (72.4% shorter elapsed time; unequal workloads, not controlled throughput benchmarking). No real CDC claimed. Business-layer baseline 1,023,079 rows remains intact.
- Git status as expected; all Phase 4 files remain untracked or modified, not yet published.

## Step 4.10 acceptance implementation

- Added `src/check_acceptance.py`, `tests/test_acceptance.py`, `docs/pipeline_acceptance.md`. 11 additional offline tests, 113 cumulative passed in preparation environment. Local acceptance subsequently passed (see results below). Read-only checks use existing source and target connection guards; no reset, no reloading, no audit writes.
- Validate source/staging counts and financial totals, 43 DQ rules, inventory and trusted FKs, seeds, five mapped non-calendar dimensions and three facts using bidirectional SQL EXCEPT with count checks, shared fact keys, seven fact metrics and 34 executive KPIs. Uses existing mapping projections; independent KPI comparison against original source analytics; not byte-for-byte raw data comparison.
- Optional audit evidence checks use caller-provided eight chronological IDs. Verified local evidence roles supplied so far: runs 2–9 (six successes, two intentional rollbacks). Inspect modes, bounds, status, ordered task records, severity counts, reconciliation scope counts, February restoration task loaded count, duplicate finding and exact KPI mismatch records. Earlier identity gaps are not errors; unrelated runs are not evaluated.

## Verified Phase 4.10 results

- Local cumulative suite: 113/113 tests passed in 0.078 seconds.
- `python -m src.check_acceptance --evidence-runs 2 3 4 5 6 7 8 9` passed all post-load acceptance gates. No data or audit writes performed.
- Nine source/staging counts (569,774 rows), three exact financial totals, 43 quality rules (0 blocking, 1,128 warning hits), 22 tables, 168 columns, 15 trusted non-cascading foreign keys, 137,328 dimension records and 315,977 fact records verified. Seed and mapped attribute checks passed; shared fact keys consistent. Seven fact baseline metrics and all 34 executive KPI comparisons passed. Total business-layer inventory: 1,023,079 stored records, excluding operational records.
- Eight selected run histories independently verified: 2 full SUCCEEDED (19/19), 3 duplicate FAILED (12/12), 4 recovery SUCCEEDED (19/19), 5 enhanced SUCCEEDED (53/53), 6 KPI failure FAILED (51/53), 7 January SUCCEEDED (51/51), 8 restoration SUCCEEDED (51/51), 9 February SUCCEEDED (51/51). Six successes and two intentional failures. Run 6 includes 32/34 KPI comparisons passed. Prior execution output verified the rollbacks; acceptance checks current state and persisted evidence, not historical transaction replay.
- All Phase 4 technical steps complete locally. Git status matched expected implementation files. Publication remains pending until commit, push and clean status are confirmed. Do not invent a milestone commit hash.
- Fixed historical source and single-writer assumptions remain. Source read-only is application policy; no production CDC, hard-crash recovery, multi-table source snapshot guarantee or byte-for-byte source equivalence claimed. Microsoft Fabric access, Power BI semantic model and DAX measures remain unverified/unimplemented.

## Next Step

Finalize Phase 4 publication: replace README.md and this checkpoint with the final documentation, stage the intended configuration, documentation, Python modules and tests, inspect the staged diff and whitespace check, commit and push to main. Verify clean working tree and remote commit. Do not run the pre-ETL acceptance on the populated database. For a read-only current-state check use `python -m src.check_acceptance`; the optional evidence IDs apply only to the matching development history.

After publication, start Phase 5, Step 5.1: verify Power BI Desktop availability and establish the SQL Server Import-mode connection to the `dw` schema (local first). Plan explicit Power Query column types and the six dimensions / three facts; verify row counts and relationships before authoring DAX. Use the validated KPI definitions and denominators from Phase 4; do not join fact tables at raw grain. Shared dimension filters apply to all relevant facts; product, seller and payment filters require grain-aware measures. Four planned report pages: Executive Overview, Fulfillment & Logistics, Customer Experience and Marketplace Performance. Additional date roles and semantic-model details to be decided and tested in Phase 5. Keep Fabric conditional on access; no paid cloud resources without approval.

## Working Method

Complete one implementation step at a time: explain, execute, verify and update the checkpoint at major milestones. Preserve completed projects and use logical Git commits. Record only demonstrated skills and verified outcomes for resume and interview preparation.
