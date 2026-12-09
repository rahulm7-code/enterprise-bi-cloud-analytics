# Phase 4 — Post-load pipeline acceptance

This is a read-only acceptance gate for the populated, fixed historical Olist warehouse. It is distinct from `tests/validate_warehouse.sql`, which requires a pre-ETL database. Run with no concurrent ETL writers and a fixed source snapshot.

## Execute

From the repository root with the configured Python environment:

```cmd
python -m unittest discover -s tests -p "test_*.py" -v
python -m src.check_acceptance
```

For the specific local evidence history recorded during development:

```cmd
python -m src.check_acceptance --evidence-runs 2 3 4 5 6 7 8 9
```

The eight IDs are explicit inputs, not universal identity values. Supply corresponding chronological IDs for another equivalent test history, or omit the optional argument to check current business data only. The evidence test expects the historical January/February windows and exact observed controlled failure findings. It is not a generic audit health monitor.

## Acceptance criteria

| Area | Expected |
| --- | --- |
| Source and staging | 9 tables, 569,774 records each layer, exact three monetary totals |
| Data quality | 43 rules, 0 blocking hits, 1,128 warning hits |
| Physical inventory | 22 tables, 168 columns, 15 enabled trusted non-cascading FKs |
| Dimensions | 137,328 records, seed checks, both directions of mapped set equality for five non-calendar dimensions |
| Facts | 315,977 records, both directions of mapped set equality for three facts, matching shared keys at order grain |
| Reconciliation | 7 fixed fact metrics and 34 executive KPIs at original report precision |
| Business inventory | 1,023,079 stored rows across staging and dimensional layers |
| Audit evidence (optional) | 8 selected runs: 6 successful and 2 deliberate failures, exact status, bounds, tasks, DQ and reconciliation scope counts |

## Historical execution evidence

| Run | Role | Status | Comparisons |
| --- | --- | --- | ---: |
| 2 | Initial full pipeline | SUCCEEDED | 19/19 |
| 3 | Duplicate injection | FAILED (rolled back) | 12/12 |
| 4 | Full recovery | SUCCEEDED | 19/19 |
| 5 | Enhanced full pipeline | SUCCEEDED | 53/53 |
| 6 | KPI discrepancy injection | FAILED (rolled back) | 51/53 |
| 7 | January 2018 replay | SUCCEEDED | 51/51 |
| 8 | February simulated missing facts | SUCCEEDED | 51/51 |
| 9 | February unchanged replay | SUCCEEDED | 51/51 |

Run 8 must show 21,352 fact writes; the other incremental replays show zero. Run 3 must retain the single blocked duplicate-customer finding. Run 6 must retain the two failed KPI records: on-time orders (-1) and breached-shipping late rate (+0.01 percentage points). Prior run output documented rollback; this read-only checker independently inspects the persisted evidence and current baseline, not the historical transactions themselves.

## Limitations

Mapped set comparison reuses the production projections, with independent source KPI checks. SQL equality follows database comparison semantics, not byte-level equality. Count and monetary source/staging checks do not establish complete raw-row equivalence. This gate assumes the fixed historical source, populated baseline, and no concurrent writers. It does not verify production CDC, every possible failure mode, or crash recovery. No source, staging, dimensional or operational rows are written. SQL Server integration verification is required locally; offline tests validate Python control logic only.
