# Incremental loading — historical cohort replay

## Scope and prerequisites

This is a bounded order-cohort replay on the already populated, fixed Olist historical snapshot. It is not CDC, a watermark service, a late-arriving event stream, or an initial load of an empty warehouse. Complete the full ETL first. Do not run other writers concurrently. Source is read-only by application design. The five reference staging tables (customers, products, sellers, geolocation_zip, product_category_translation) remain unchanged; dimensions are reconciled against the full staging snapshot and changes cause rollback. Reference attributes are not extracted in incremental mode.

Use half-open purchase timestamp intervals `[start, end)` with midnight bounds, dates in the known purchase range (2016-09-04 through exclusive 2018-10-18), and a maximum 31-day window. Related items, payments and reviews follow their parent order, regardless of their own timestamps. Empty cohorts are rejected. No fabricated real-time arrival dates or source modifications.

## Processing

1. Open independent source, business and audit connections, validate target/source database context, create an INCREMENTAL audit run with the batch bounds.
2. Verify full baseline counts and build a temporary cohort key set from existing staging orders. Replace only the selected order, item, payment and review staging rows, using parameterized SQL and bounded source extraction. Check source/extracted/staged counts and cohort membership.
3. Recheck full staging counts and all 43 DQ rules; persist findings. Any blocking issue rejects the transaction.
4. Validate reference dimensions using the existing Type 1 implementation; any insert/update indicates a changed reference snapshot and rejects the transaction.
5. Materialize cohort-scoped expected facts using existing projections, update changed rows, insert missing rows, reconcile counts and mapped attributes both ways using EXCEPT. Other facts are not written. Full warehouse fact counts must remain unchanged.
6. Persist 10 cohort checks (four staging counts, three fact counts, three exact financial totals), seven full staging/fact baseline comparisons, and 34 source/warehouse executive KPI comparisons (51 per successful incremental execution). Commit only after all checks pass. Preserve independent audit history on failure. Audit success is recorded after business commit.

The source timestamp predicate restricts transferred rows, but SQL Server may scan larger tables; full DQ, dimension validation and KPI reconciliation still run. This is not proof of reduced end-to-end latency or a transactional multi-table source snapshot. Source/staging row counts and sums do not establish byte-for-byte equality of every source field. Failed early checks may be logged only as task/run errors. Uncertain commit and audit-finalization outcomes require inspection; no automatic hard-crash recovery.

## Live acceptance (Windows CMD)

```cmd
python -m src.run_incremental --start 2018-01-01 --end 2018-02-01
python -m src.run_incremental --start 2018-02-01 --end 2018-03-01 --simulate-missing
python -m src.run_incremental --start 2018-02-01 --end 2018-03-01
python -m src.check_reconciliation
```

The first command replays January on the full unchanged baseline. The second deliberately removes only February's existing fact records **within the uncommitted business transaction** and restores them through the same cohort upsert; no missing-state commit occurs. The simulation verifies insertion equals the removed cohort count and restores the full 315,977 fact-row baseline. On an error the entire business transaction is rolled back. The third command replays February without injection and should have zero fact inserts/updates. January and February windows are adjacent and disjoint by definition; the last command independently checks all 34 KPIs. Stop on unexpected failure. Audit runs identify mode, timestamps and bounds; the synthetic run is a test of restoration rather than evidence of real new transactions arriving in Olist.

Expected successful run: five tasks, 0 blocking findings, 1,128 warning hits (full staging scope), 51/51 persisted reconciliations. Cohort sizes and measured times must come from live execution. Unit tests mock SQL connections and verify contract/transaction behavior, not SQL Server query semantics.
