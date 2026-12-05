# Warehouse contract and manual SQL

The warehouse is TELECOM_DB. Its confirmed objects are RAW.TRA_TRAFFIC_SOURCE,
STAGING.TRA_TRAFFIC_CLEAN, ANALYTICS.FACT_TELECOM_QUARTERLY,
ANALYTICS.VW_YEARLY_TELECOM_SUMMARY and ANALYTICS.VW_TELECOM_DATA_COVERAGE.
The [warehouse contract](../config/warehouse_contract.json) records exact columns,
types, nullability and supporting evidence. STAGING standardizes RAW text into
validated quarterly keys and numeric measurements for Analytics.

## Source-to-target columns

RAW has nine nullable VARCHAR(16777216) fields in the following order. STAGING has
nullable NUMBER(38,0) period keys and seven nullable FLOAT metrics. The fact uses
the same short aliases and metric types, with required YEAR/QUARTER keys.
Units follow the original source labels; the pipeline performs no unit conversion.

| Exact RAW name | STAGING / fact name | Historical NULL count |
| --- | --- | ---: |
| Year | YEAR | 0 |
| Quarter | QUARTER | 0 |
| Outgoing International Minutes Million | OUTGOING_INT_MIN_M | 0 |
| Incoming International Minutes Million | INCOMING_INT_MIN_M | 0 |
| Mobile Local Minutes Million | MOBILE_LOCAL_MIN_M | 4 |
| Fixed Local Minutes Million | FIXED_LOCAL_MIN_M | 15 |
| Fixed Broadband Consumption Million Gb | FIXED_BROADBAND_GB_M | 32 |
| Mobile Broadband Consumption Million Gb | MOBILE_BROADBAND_GB_M | 32 |
| International Internet Capacity Mbps | INTERNET_CAPACITY_MBPS | 1 |

The thirteen-column fact additionally requires QUARTER_START_DATE DATE,
SOURCE_TABLE and ANALYTICS_BATCH_ID VARCHAR(16777216), and
ANALYTICS_LOADED_AT TIMESTAMP_TZ(9). RAW and STAGING have no file-hash/batch fields.
RAW and the fact have no declared primary/unique keys; do not rely on database
constraints to prevent duplicate periods. Other constraint evidence is unverified.
View projections are known from SQL, but their result types/nullability still
lack live DESCRIBE evidence. The yearly view reports quarter coverage and Q4
capacity; the coverage view distinguishes absent quarters from NULL measurements.
Neither supplies unqualified annual usage totals. Incomplete 2026 coverage is partial.

## Recorded warehouse validation

The manual quality report recorded on **2026-11-09** contains user-reported
Snowflake findings: 66 valid records, years 2010-2026, no duplicate YEAR/QUARTER
keys and the metric NULL counts above, totaling 84. The user confirmed the same
missing values exist in RAW. Their business cause is unknown; they do not mean
zero usage or capacity. Warehouse validation/reconciliation was reported as
passed by the project owner. These recorded results have not been independently
reverified against the live warehouse.
Local source checks establish the exact consecutive coverage 2010 Q1-2026 Q2.

STAGING names/types/nullability come from the supplied **2026-11-10 DESCRIBE
export**. RAW and fact definitions are supported by supplied live
DESCRIBE results on **2026-11-15**. These records do not establish today's warehouse
state. The [dataset guide](../data/raw/README.md) retains the original file hash,
format and unresolved provenance.

## Manual execution order

**STAGING SQL has not been compiled or executed against Snowflake.**
All DDL/DML requires review and separate execution approval. Inspect existing
objects before running applicable steps; do not recreate or reload validated data.

| Order | Script / action | Purpose |
| --- | --- | --- |
| 0 | [000_create_telecom_db.sql](../sql/000_create_telecom_db.sql) | Optional database/schema setup; IF NOT EXISTS does not validate existing definitions |
| 1 | [001_create_raw_tra_traffic_source.sql](../sql/001_create_raw_tra_traffic_source.sql) | Nine source-string fields; CREATE fails for an existing table |
| 2 | Manual RAW import or existing-data verification | Match the approved CSV's data records, columns and missing cells |
| 3 | [002_create_staging.sql](../sql/002_create_staging.sql) | STAGING definition with nine nullable columns |
| 4 | [003_load_staging.sql](../sql/003_load_staging.sql) | Manual RAW-to-STAGING load with validation, transaction and reconciliation checks |
| 5 | [analytics/001_preflight.sql](../sql/analytics/001_preflight.sql) | Read-only STAGING quality profile for the reference snapshot |
| 6 | [analytics/002_create_fact.sql](../sql/analytics/002_create_fact.sql) | Fact definition; CREATE fails for an existing table |
| 7 | [analytics/003_load_fact.sql](../sql/analytics/003_load_fact.sql) | Insert-only load for the 66-period reference snapshot |
| 8 | [analytics/004_create_views.sql](../sql/analytics/004_create_views.sql) | Yearly/metric coverage views; existing names are not replaced |
| 9 | [analytics/005_reconcile.sql](../sql/analytics/005_reconcile.sql) | Read-back counts, duplicate keys, NULL coverage and 2026 summary |

RAW must contain records only. The original file's data begins on physical line
10, after metadata, two header rows and a blank separator. Preview the manual
import rather than relying on the metadata's incorrect declared count of 68.
Preserve quoted years and decimal text. RAW has no source-file hash columns, so
retain the exact file hash/import evidence separately. No automatic RAW loader exists.

Before running the STAGING block, set `expected_source_rows` to the approved
positive input count: 66 only for the original snapshot. Its default NULL blocks
an unreviewed run. Pause all RAW/STAGING writers and use a fresh worksheet
transaction. DDL/setup remains separate from the DML transaction.

The STAGING load validates numeric syntax before strict casts, integral years 1900-2100
and quarters 1-4, duplicate source/target keys and invalid target metrics. SQL
accepts ASCII decimal digits and trims outer spaces; malformed separators,
scientific notation, negative values, NaN/inf and header text are rejected.
Only NULL/empty metric cells become NULL; zero stays zero. No TRY cast hides an
invalid value. Nonfinite projections and nonzero-to-zero FLOAT underflow fail.
Normal binary representation remains approximate; exact text stays in RAW.

Only absent keys are inserted. Every incoming metric is reconciled with NULL-safe
equality; a changed existing key rolls back all new inserts. Target row-count
changes and uniqueness are checked before commit, with SQLROWCOUNT captured
immediately. The block refuses a caller's existing transaction and rethrows the
original failure even if rollback cleanup fails. After uncertain COMMIT
acknowledgement, inspect session state and reconcile before retrying.

Unchanged reruns are designed to insert zero rows; other target periods remain.
Source count alone does not prove file identity/completeness. The STAGING load
does not enforce combined-calendar continuity or coordinate concurrent writers;
use [incremental scope checks](incremental.md) and pause writers operationally.

## Snapshot restriction and verification limits

The Analytics loader requires **exactly 66 consecutive periods from
2010 Q1 through 2026 Q2**, with seven metric NULL counts **0, 0, 4, 15, 32, 32, 1**.
It is insert-only, verifies lineage and read-back, and rejects extra/revised or
conflicting target periods. Use a fresh transaction with writers paused. The
preflight's 2010-2026 range and reconciliation's 2026 query also target that snapshot.
Do not use this sequence as a general future-quarter Analytics publisher.

The last offline suite passed 324 tests, including DDL/contract comparison,
SQL numeric-grammar checks against the real source and malformed inputs, write
boundary checks and connector-based statement splitting. These are static checks,
not a Snowflake compiler or proof of transaction, rerun or rollback behavior.
Actual metadata/permissions, SQL compilation, conversions and intentional failure
recovery still require separately approved live verification. Python executes no
warehouse writes; optional [read-only diagnostics](incremental.md#float-checks)
do not establish original source identity or authorize a load.
