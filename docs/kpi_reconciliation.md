# Executive KPI reconciliation (Step 4.8)

Reference: original [11_kpi_summary.sql](https://github.com/rahulm7-code/sql-business-analysis/blob/main/sql/11_kpi_summary.sql), with the original order_financials, delivery_performance and order_latest_review views. The original repository and database are not modified. The warehouse uses only `dw` tables; no staging-derived KPI substitutions. The fixed historical source and single-writer assumptions still apply.

| Group | Metrics | Source scope | Warehouse scope |
| --- | ---: | --- | --- |
| Commercial | 6 | Delivered rows in order_financials (orders with items) | Item facts grouped to order, delivered status |
| Customer retention | 6 | All delivered core orders joined to stable customer identity | Order facts joined to customer and status dimensions |
| Time to second purchase | 2 | Delivered repeat customers | Same cohort, deterministic order by timestamp then order_id |
| Fulfillment | 6 | delivery_performance (delivered, actual and estimated timestamps present) | Orders with non-null on_time_flag |
| Review coverage and quality | 4 | Timing-eligible orders left joined to latest review | Timing-eligible order facts, selected review score |
| Delay versus reviews | 4 | Early and 8+ days late, reviewed timing-eligible orders only | Same segments and non-null selected review |
| Shipping-limit impact | 6 | Timing-eligible orders with items and carrier timestamp, MAX of per-item breach | Timing-eligible order facts with non-null aggregate breach flag |
| Total | 34 | | |

Counts compare exactly; monetary values, averages and percentages use the original report's two-decimal SQL casts. Percent values are percentage points, not proportions. Tolerance is zero **at report precision**, not a claim of equality of unrounded measures. The 90-day retention eligibility window is relative to the latest delivered purchase, not the current date. Missing scores are not counted as low reviews; original core review scores are non-null. No raw one-to-many fact joins. Repeated counts in the original report are represented once. The source SQL is the reference, not an independent proof of real-world accuracy. This scope covers the executive summary, not every category, geography or payment-breakdown analysis in the original project.

## Verification commands

```cmd
python -m unittest discover -s tests -p "test_*.py" -v
python -m src.check_reconciliation
python -m src.run_etl
python -m src.run_etl --kpi-self-test
```

The standalone comparison is read-only and does not create a run. The integrated full run stores 34 actual source/target pairs in `SOURCE_WAREHOUSE_KPI_PRECOMMIT` in addition to the 19 existing precommit controls, then rejects a mismatch before business commit. The self-test deliberately flips one on-time flag from 1 to 0 in the uncommitted fact table, checks the persisted failed comparison (on_time_orders variance -1) and original KPI baseline after rollback. The synthetic failure remains in audit history. Do not run concurrently with other loaders. Missing results/SQL errors still fail the run; the previous 19 checks can raise before a mismatch row is available. No change to existing historical audit records. No business-data changes are intentionally retained by the self-test.
