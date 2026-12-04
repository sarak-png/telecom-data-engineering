# SQL script index

Seven SQL scripts remain. They describe the current TELECOM_DB architecture and
preserve the validated historical snapshot workflow. No SQL is executed by this
index or by the Python read-only comparison workflow.

## Current object definitions

| Script | Responsibility |
| --- | --- |
| [000_create_telecom_db.sql](../sql/000_create_telecom_db.sql) | CREATE DATABASE IF NOT EXISTS TELECOM_DB; manual setup only |
| [006_create_raw_tra_traffic_source.sql](../sql/006_create_raw_tra_traffic_source.sql) | Nine original RAW source columns as nullable VARCHAR; CREATE fails on an existing table |
| [analytics/002_create_fact.sql](../sql/analytics/002_create_fact.sql) | Thirteen-column Analytics fact with nullable FLOAT metrics and required period/date/lineage fields |
| [analytics/004_create_views.sql](../sql/analytics/004_create_views.sql) | Yearly summary and metric-coverage views; CREATE fails for existing names |

The contract remains RAW.TRA_TRAFFIC_SOURCE -> STAGING.TRA_TRAFFIC_CLEAN ->
ANALYTICS.FACT_TELECOM_QUARTERLY and its views. Exact columns and evidence are in
the [warehouse contract](warehouse-contract.md).

**Deferred gap:** there is no current-contract STAGING creation/loading script.
STAGING metadata is documented from supplied DESCRIBE evidence. Implementing its
DDL or loading is a separate phase; the retired legacy preview cannot fill this gap.

## Historical snapshot checks and load

| Script | Responsibility and limits |
| --- | --- |
| [analytics/001_preflight.sql](../sql/analytics/001_preflight.sql) | SELECT quality checks against STAGING; includes the original 2010-2026 range |
| [analytics/003_load_fact.sql](../sql/analytics/003_load_fact.sql) | Transactional insert-only MERGE with exact 66-quarter validation, fixed NULL counts, lineage and read-back reconciliation |
| [analytics/005_reconcile.sql](../sql/analytics/005_reconcile.sql) | SELECT counts, duplicates, coverage and historical 2026 summary checks |

These scripts remain byte-for-byte unchanged. They preserve evidence for the
validated 2010 Q1-2026 Q2 snapshot, not a general future-quarter publisher.
The historical load requires a fresh worksheet transaction and paused writers.
Review existing objects and obtain approval before any manual DDL/DML. CREATE
scripts do not replace existing objects. Python does not execute these scripts.

## Retired legacy workflow

The metadata-enriched RAW/OPS executor and these five scripts were removed:

| Historical filename | Retired responsibility |
| --- | --- |
| `001_bootstrap.sql` | Legacy RAW/STAGING/MART/OPS objects, file formats and stage |
| `002_merge_raw.sql` | JSON-bound insert-only MERGE into metadata-enriched RAW.TRA_TRAFFIC |
| `003_monitoring.sql` | Legacy RAW/OPS count and batch monitoring |
| `004_staging_preview.sql` | Source-hash-scoped NUMBER(38,6) preview of legacy RAW |
| `005_mart_preview.sql` | Quarter-date projection from legacy STAGING.TRA_TRAFFIC |

All are recoverable from the local `backup-original` branch, without duplicate
archive copies. For example, `git show backup-original:sql/001_bootstrap.sql`
displays historical source without switching branches or executing SQL.
Their schemas differ from the current contract. No replacement writer was added.

The Python adapter owns a fixed SELECT independently of these scripts. See the
[read-only guide](snowflake-readonly-dry-run.md) and [documentation index](README.md).
