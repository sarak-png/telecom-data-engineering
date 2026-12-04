# Current warehouse contract

Recorded on 2026-11-15 for Step 1 of automation preparation. Contract version 1.1
incorporates the user's verified live DESCRIBE results for RAW and the fact table.
The canonical object, column, type, nullability, and source-to-target mapping is
`config/warehouse_contract.json`. Documentation and local checks reference that
file. Historical SQL definitions remain the evidence for their original designs.

## Confirmed object names

| Contract key | Fully qualified object | Kind | Column evidence |
| --- | --- | --- | --- |
| raw_source | TELECOM_DB.RAW.TRA_TRAFFIC_SOURCE | Table | User-supplied verified live DESCRIBE results for nine nullable VARCHAR(16777216) columns |
| staging_clean | TELECOM_DB.STAGING.TRA_TRAFFIC_CLEAN | Table | Nine columns confirmed by the supplied DESCRIBE export |
| quarterly_fact | TELECOM_DB.ANALYTICS.FACT_TELECOM_QUARTERLY | Table | User-supplied verified live DESCRIBE results for all thirteen columns |
| yearly_summary | TELECOM_DB.ANALYTICS.VW_YEARLY_TELECOM_SUMMARY | View | Six projected columns in sql/analytics/004_create_views.sql |
| data_coverage | TELECOM_DB.ANALYTICS.VW_TELECOM_DATA_COVERAGE | View | Nine projected columns in sql/analytics/004_create_views.sql |

The user confirmed all five object names. STAGING types/nullability are backed
by the supplied `tra_traffic_clean_schema_2026-11-10-0841.csv` DESCRIBE results.
RAW and fact types/nullability are now marked `verified_from_live_describe`,
based on the user's supplied results. The exact nine RAW names retain the
previously recorded spelling, case, and order. The user confirmed the two table
definitions have no primary key or unique key. Their `constraints` entries record
empty `primary_key` and `unique_keys` arrays. Missing constraint evidence for
other objects remains unverified.

STAGING retains its earlier DESCRIBE-export evidence for column names, types,
and nullability. This update supplies additional verification for RAW and the
fact table. View projection names are recorded from local SQL. View result types and nullability
use JSON null to indicate unknown metadata pending DESCRIBE results. That JSON
null describes missing contract evidence, separate from a NULL measurement.

The JSON stores column order as well as names. RAW names preserve the quoted
case and spaces from the source CSV. All nine RAW fields are nullable
VARCHAR(16777216). STAGING contains two nullable NUMBER(38,0) period keys and
seven nullable FLOAT measurements. The verified fact definition uses required
NUMBER(38,0) period keys and a required DATE quarter start. Its seven FLOAT
metrics are nullable. SOURCE_TABLE and ANALYTICS_BATCH_ID are required
VARCHAR(16777216), and ANALYTICS_LOADED_AT is required TIMESTAMP_TZ(9).
The source-to-STAGING-to-fact aliases
are explicitly enumerated in `column_mapping`.

RAW and STAGING have no declared file hashes or batch columns. The fact's
source-table reference identifies a relation, with source-snapshot lineage still
an open design issue. The current fact key remains YEAR/QUARTER. NULL metrics
retain their established meaning throughout the documented mapping.

## Safe configuration changes

`snowflake_config.py` reads the JSON using Python's standard library and exposes
`WAREHOUSE_CONTRACT` and `DEFAULT_DATABASE`. Importing this configuration reads
local metadata. Existing environment-variable requirements and explicit database
overrides keep their established behavior.

`.env.example` points to the canonical contract. Connection settings retain
existing authentication and identifier checks. The fixed SELECT verifies fact
access; the separate database-discovery utility is retired. Python warehouse
workflows are read-only; the legacy writer is retired.

The source validator's `COLUMNS` tuple remains the original CSV format contract.
The local transformer now uses the confirmed short metric aliases and returns
`staging` and `analytics` business-row lists with Python integers, exact Decimal
metrics, dates and None. STAGING has nine business columns; Analytics has those
nine plus QUARTER_START_DATE. Its three execution-lineage columns are explicitly
deferred to approved warehouse execution. File/row lineage stays separate from
table rows. This is an offline preparation format, not a complete load payload.

## Retired objects and remaining integration limits

The contract's `legacy_objects` entries remain unchanged as historical metadata.
RAW.TRA_TRAFFIC, STAGING.TRA_TRAFFIC, MART.FACT_TELECOM_QUARTERLY and
OPS.INGESTION_BATCHES have no automatic replacements. Their earlier writer,
SQL workflow and live-write test were removed from this branch and remain on
`backup-original`. No warehouse object was changed or dropped by retiring local files.

The current RAW table has nine source columns, not the earlier fourteen-column
metadata-enriched layout. The transformer uses current aliases and Decimal
business projections, with file lineage outside the table rows. Warehouse FLOAT
conversion and three Analytics execution-lineage fields remain deferred.
Current-contract STAGING creation/loading is now prepared in
`sql/002_create_staging.sql` and `sql/003_load_staging.sql` for manual review only.
The load is insert-only and has not been compiled or executed against Snowflake.
See the [ordered SQL workflow](sql-index.md) for prerequisites and safeguards.

`tests/test_snowflake.py` now tests shared authentication, identifier security,
CUSTOMERS protection and credential handling only. Current-contract
DDL and views are checked as source text in `tests/test_warehouse_contract.py`.
Historical SQL rationale remains in the [SQL index](sql-index.md) and
[Analytics review](analytics-sql-review.md). No compatibility adapter or new writer
was introduced.

## Historical baseline

`historical_baseline` records the original 66 rows, 2010 Q1 through 2026 Q2,
source SHA-256, and the seven metric NULL counts 0, 0, 4, 15, 32, 32, and 1.
Its scope is the validated historical fixture. The existing Analytics load block
continues to enforce that snapshot through its original SQL logic.

All historical SQL files, including the Analytics load block, are preserved
byte-for-byte in this change. The original raw file is preserved as well.
The contract is a local metadata layer for subsequent reviewed implementation.
Incremental processing and scheduling remain future work.

## Local verification

`tests/test_warehouse_contract.py` checks the exact five-object set, the complete
nine-column mapping, STAGING DESCRIBE metadata, verified RAW/fact metadata,
view projection names, evidence gaps, and the historical source fingerprint and
NULL counts. SQL files are inspected as text; no writer-plan test remains.

The historical CREATE scripts use VARCHAR and TIMESTAMP_TZ without explicit
parameters. Their text checks normalize those declarations to the explicit
VARCHAR(16777216) and TIMESTAMP_TZ(9) values supplied by the verified DESCRIBE
results. Contract values retain the full precision and length information.

Run the retained offline contract, ingestion, transformation and connection tests
with pytest caching disabled. All connections in these tests are mocked. The
legacy live-write test has been retired; no separate exclusion is required.

```powershell
conda activate telecom_de
python -m pytest tests/test_warehouse_contract.py tests/test_ingestion.py tests/test_transformation.py tests/test_snowflake.py -q -p no:cacheprovider --basetemp data/ingestion/contract-tests-NEW-UNUSED-DIRECTORY
```

Choose a fresh temporary path for each run because pytest may clean an existing
basetemp directory.

### Contract 1.1 verification on 2026-11-15

The local contract suite passed **17 tests in 0.67s** using `telecom_de`:

```powershell
python -m pytest tests/test_warehouse_contract.py -q -p no:cacheprovider
```

The update modifies config/warehouse_contract.json, this guide, and
tests/test_warehouse_contract.py. Verification compared the original RAW names,
STAGING/view metadata, alias mapping, historical baseline, SQL files, Python
application files, and original CSV against their pre-update values. Every
comparison matched. Tests inspected local metadata and SQL text.

### Initial contract 1.0 verification on 2026-11-15

The selected suite passed **64 tests in 0.83s** using the dedicated `telecom_de`
interpreter. Fourteen cases cover the new warehouse contract and fifty cover
the existing source, transformation, authentication, and legacy fake-connection
behavior. Two initial view-inspection checks exposed limitations in the new test
parser for digit-containing aliases and direct projection columns. Those checks
were corrected before the successful run.

The SQLite-executing pipeline tests and live Snowflake test were excluded from
this run. SQL text checks and fake connections supplied the contract assertions.
Fingerprint comparison confirmed all twelve existing SQL files and the original
raw CSV were byte-for-byte identical to their pre-change versions.

New files are config/warehouse_contract.json, this guide, and
tests/test_warehouse_contract.py. Modified files are README.md, .env.example,
telecom_pipeline/snowflake_config.py, telecom_pipeline/snowflake_loader.py, and
the descriptive module header in tests/test_snowflake.py. Pytest temporary files
and Python bytecode are generated under ignored runtime directories.
