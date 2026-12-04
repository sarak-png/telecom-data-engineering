# Local transformation preparation

## Current version 2

Run from the repository root in `telecom_de`:

```powershell
python -m telecom_pipeline.transformation data/raw/tra-open-data-traffic.csv
python -m telecom_pipeline.transformation data/raw/tra-open-data-traffic.csv --output data/processed/tra-local-v2.json
```

`transform(frame, source_sha256)` now returns a report dictionary rather than a
pair of DataFrames plus quality results. `build(source)` adds inspection metadata.
Both use `staging` and `analytics` lists with the confirmed short column aliases.
STAGING has nine business fields; Analytics adds QUARTER_START_DATE for ten.
YEAR/QUARTER are Python integers, metrics are exact Decimal values or None, and
quarter dates are Python dates. JSON retains Decimal strings, ISO dates and nulls.
The old `mart` key and `mart_rows` CLI count are replaced by `analytics` and
`analytics_rows`; the CLI command itself is unchanged.

The obsolete NUMBER(38,6) limit and `warehouse_decimal()` helper are removed.
Shared validation still rejects malformed, negative and nonfinite source values.
More than six fractional digits or 32 integral digits are no longer rejected
solely for that legacy type. This does not certify FLOAT range or precision:
no FLOAT conversion, tolerance or warehouse write occurs here.

Source SHA-256 remains in the report. A separate `lineage` list links YEAR/QUARTER
to the first source data-row ordinal and its unchanged hash formula
`SHA256(source_sha256 + ':' + ordinal)`. Identical duplicates retain the first
ordinal; conflicting periods reject the snapshot. No extra metadata fields are
inserted into the nine-column STAGING projection.

`warehouse_lineage` identifies the planned STAGING source table and explicitly
lists deferred fact fields: SOURCE_TABLE, ANALYTICS_BATCH_ID and
ANALYTICS_LOADED_AT. These must be supplied by an approved warehouse execution,
not fabricated by offline preparation. The Analytics business projection alone
is **not a complete thirteen-column load payload**. The original raw file,
current-contract SQL and historical load evidence remain unchanged. The legacy
writer and its obsolete SQL are retired and recoverable from `backup-original`.

Identical version-2 exports remain reusable. A version-1 export has a different
schema/version and cannot be overwritten: choose a new output filename.
Source-directory protection and existing output-conflict handling still apply.

## Historical version-1 preparation (2026-11-09)

The following commands, structures and results describe the earlier version and
are retained as evidence; use the version-2 guidance above for current execution.


After Google/Microsoft OAuth configuration was added, the full offline suite
passed **72 tests**, with one live test skipped (1.85s). The live authentication
attempt timed out; see [current authentication status](archive/phase3-verification.md).

The user manually checked Snowflake and reported that TELECOM_DB is absent.
This is a user-reported finding; the connector has not verified it independently.
**No cloud object creation or modification is authorized.** CUSTOMERS and
CUSTOMER_DETAILS remain untouched.

## Execute in telecom_de

```powershell
conda activate telecom_de
python -m telecom_pipeline.pipeline data/raw/tra-open-data-traffic.csv
python -m telecom_pipeline.transformation --output data/processed/tra-local-v1.json
python -m telecom_pipeline.transformation --output data/processed/tra-local-v1.json
python -m pytest -q
```

The transformation module imports no Snowflake connector. It reuses the existing
CSV/Excel readers and validation, operates on a single snapshot, and writes only
derived local output. Output is excluded from Git.

## Transformation rules

| Source/check | Behavior |
| --- | --- |
| Year `2,026.00` and quarter `2.00` | Required, validated integer values; Pandas Int64 |
| Metric strings | Exact Python Decimal; units unchanged |
| Warehouse precision | Reject overflow or fractional precision beyond NUMBER(38,6); no rounding |
| Missing metric | Retain None/null; never impute zero |
| Metric column names | Uppercase with underscores |
| Quarter date | First day of its calendar quarter |
| Identical period duplicates | Keep first occurrence; count duplicates |
| Conflicting values for same period | Reject entire snapshot |
| Lineage | Source SHA-256 plus first corresponding RAW row hash |

Staging has 11 columns: record hash, source hash, year, quarter, and seven metrics.
Mart has 11: year, quarter, quarter-start date, seven metrics, source hash. No
snapshots are combined and no latest-record policy is invented. Warehouse load
timestamps/batch IDs are left to future warehouse execution, not fabricated here.

The JSON export includes the transformation version, quality/inspection reports,
and both tables. Decimal values serialize as exact strings, dates as ISO dates,
and missing cells as JSON null. In-memory tables retain typed Decimal/date/Int64
values. Original text formatting remains preserved in the raw source.

Identical exports return REUSED. A different existing output raises an error;
choose a new filename rather than overwriting it. Output cannot be placed in the
raw source directory. A process interruption can leave a partial newly created
export; inspect it and use a new output path instead of silently replacing it.

## Historical SQL previews

The earlier legacy STAGING/MART preview workflow is retired. Its source remains
on `backup-original`; use the [current SQL index](sql-index.md) for the retained
manual warehouse scripts. Current-contract STAGING DDL/load SQL is now a
manual-review draft; it has not been executed in Snowflake.

## Actual results

66 source rows produced 66 staging rows and 66 mart rows. All 84 missing metric
cells were preserved; duplicate source rows: 0. Quarter dates range from
2010-01-01 to 2026-04-01. Export returned CREATED, then REUSED on the identical
rerun. Tests: **67 passed, 1 live test skipped in 1.84s**.

Original raw SHA-256 remained:
`12669dca1700108add4eeab7e5ff15dba6e1a32d4ec41e2e8cc61d1f7af28ddd`.

See [private authentication setup](snowflake-authentication.md) for the next
read-only connection check. No successful authentication is claimed.
