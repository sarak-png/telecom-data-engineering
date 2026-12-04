# Manual Snowflake SQL workflow

Nine scripts describe RAW -> STAGING -> ANALYTICS in TELECOM_DB. All SQL is for
manual review and separately approved execution. Python does not execute it.
The [contract](warehouse-contract.md) remains version 1.1 and is unchanged.

## Execution order

Run only applicable steps; existing objects/data do not need to be recreated or
reloaded. Review DESCRIBE results against the contract before any DDL/DML.

| Step | Script / action | Purpose |
| --- | --- | --- |
| 0 | [000_create_telecom_db.sql](../sql/000_create_telecom_db.sql) | Optional database and RAW/STAGING/ANALYTICS schema setup; IF NOT EXISTS does not verify existing definitions |
| 1 | [001_create_raw_tra_traffic_source.sql](../sql/001_create_raw_tra_traffic_source.sql) | Nine original nullable VARCHAR fields; renamed from the earlier 006 filename, definition unchanged |
| 2 | Manually verify existing RAW data or load the reviewed source | RAW must contain data records only, not metadata or bilingual header rows |
| 3 | [002_create_staging.sql](../sql/002_create_staging.sql) | Missing current-contract DDL: nullable NUMBER(38,0) YEAR/QUARTER and seven nullable FLOAT fields |
| 4 | [003_load_staging.sql](../sql/003_load_staging.sql) | Validated, transactional, insert-only RAW-to-STAGING load; requires approved expected source count |
| 5 | [analytics/001_preflight.sql](../sql/analytics/001_preflight.sql) | Read-only STAGING profile for the historical Analytics snapshot |
| 6 | [analytics/002_create_fact.sql](../sql/analytics/002_create_fact.sql) | Thirteen-column fact definition, including required date/lineage |
| 7 | [analytics/003_load_fact.sql](../sql/analytics/003_load_fact.sql) | Preserved insert-only historical snapshot loader |
| 8 | [analytics/004_create_views.sql](../sql/analytics/004_create_views.sql) | Yearly coverage/Q4-capacity and per-metric coverage views |
| 9 | [analytics/005_reconcile.sql](../sql/analytics/005_reconcile.sql) | Post-load counts, duplicates, NULL coverage and historical 2026 summary |

CREATE TABLE/VIEW statements fail for existing names; no object is replaced.
Database/schema setup is optional and separate from transactional loading. All
five Analytics files retain their original bytes. No scripts were merged: setup,
preflight, guarded loads and read-back checks have distinct review boundaries.

## RAW prerequisites

The original CSV has six metadata lines, English/Arabic headers and a blank
separator; actual records start on physical line 10. Inspect it with the Python
ingestion command before any manual upload. Confirm the import preview maps all
nine columns, preserves quoted years/decimal strings and empty metrics, and loads
only the 66 original data rows. Do not interpret the metadata's declared 68 as
actual record count. A new source needs its own reviewed count and provenance.
See the [acquisition guide](../data/raw/README.md) and
[source inspection](tra-source-inspection.md). No automatic RAW loader is supplied.
The RAW table has no source-file hash columns: retain file hash/import evidence
separately and compare approved source content before loading STAGING.

## STAGING load safeguards

Before running the complete block, replace `expected_source_rows INTEGER DEFAULT
NULL` with the reviewed positive input count (66 only for the historical file).
The unedited draft fails safely. Pause **all RAW/STAGING writers** and use a fresh
worksheet transaction. The block refuses an existing caller transaction; it
contains no DDL or temporary objects that could implicitly commit inserts.

- Validate nonempty expected row count, required integral keys and project ranges
  1900-2100 / quarters 1-4. SQL accepts ASCII decimal digits and trims outer spaces.
- Validate decimal/thousands-separator syntax before casting. Negative values,
  scientific notation, NaN/inf, malformed separators and header text are rejected.
- Preserve NULL/empty metric cells using NULLIF(TRIM(value), ''). Zero stays zero.
  Strict TO_NUMBER/TO_DOUBLE conversions throw; no TRY casts mask invalid input.
- Reject nonfinite FLOAT projections and nonzero source values that underflow to
  zero. Ordinary decimal-to-binary representation remains approximate, with no
  tolerance or original-precision recovery. Exact text remains in RAW.
- Reject every duplicate source key, including identical duplicates; reject
  duplicate/invalid target keys and nonfinite/negative target metrics.
- Insert only absent YEAR/QUARTER keys. Reconcile every source metric with
  NULL-safe equality. A revised existing key causes reconciliation failure and
  rolls back all inserts; no historical value is updated.
- Capture SQLROWCOUNT immediately, reconcile target count changes and recheck
  target key uniqueness before committing. Return source NULL count and row totals.
- Preserve the original exception even if rollback cleanup fails. If COMMIT
  acknowledgement is uncertain, inspect session state and reconcile before retrying.

Unchanged reruns insert zero rows. Other valid target periods remain intact, so a
reviewed quarter-only RAW input can be landed without deleting history. This is
manual SQL, not an automatic publisher. The draft does not infer file completeness,
enforce a combined quarterly calendar or resolve concurrent writers. Review source
scope/continuity using the [incremental classifier](incremental-loading-design.md).
Pausing writers is an operational prerequisite, not a distributed lock guarantee.

## Historical Analytics boundary

The preserved Analytics loader accepts exactly 66 consecutive quarters from
2010 Q1 through 2026 Q2 and metric NULL counts 0, 0, 4, 15, 32, 32, 1. It rejects
extra/revised/conflicting target periods. Its insert-only transaction, lineage and
read-back reconciliation are unchanged. Do not run it as a future-quarter loader;
new Analytics publication requires a separately reviewed change. The preflight's
2010-2026 range and final reconciliation's 2026 query are historical checks too.

## Offline evidence and remaining live verification

Offline tests compare DDL to the contract, exercise the SQL numeric grammar on
real and malformed source values, inspect write boundaries, and lexically split
statements using the installed connector. These checks do not compile Snowflake
Scripting or execute transaction/rollback/rerun behavior. No SQL parser dependency
was installed and no live connection was made.

Live syntax, actual DESCRIBE metadata/permissions, regex and conversion behavior,
rollback/reconciliation on intentional failures, empty/nonempty target reruns and
coordination with other writers still need separately approved verification.
Snowflake documents [TO_DOUBLE conversion](https://docs.snowflake.com/en/sql-reference/functions/to_double),
[SQLROWCOUNT capture](https://docs.snowflake.com/en/developer-guide/snowflake-scripting/dml-status)
and [exception rethrowing](https://docs.snowflake.com/en/developer-guide/snowflake-scripting/exceptions).
Use the [FLOAT diagnostics](float-conversion-validation.md) after any separately
approved load; projection agreement cannot prove original source identity.

The earlier RAW/OPS/MART writer and its five legacy scripts remain recoverable
from the local `backup-original` branch, not duplicated in archive folders. See
[documentation navigation](README.md) for history and current guides.
