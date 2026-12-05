# Local pipeline

Use the [root setup](../README.md#run-locally) and dedicated `telecom_de`
environment. Run commands from the repository root after acquiring the
[historical CSV](../data/raw/README.md). Choose that interpreter in VS Code;
notebooks are optional and no machine-specific editor settings are required.
`requirements-snowflake.txt` includes core requirements plus the connector imported
by mocked tests; core ingestion alone can use `requirements.txt`.

## Read and validate

```text
python -m telecom_pipeline.ingestion data/raw/tra-open-data-traffic.csv
python -m telecom_pipeline.pipeline data/raw/tra-open-data-traffic.csv
```

`ingestion.py` reads immutable file bytes, computes SHA-256 and parses strings.
It supports TRA bilingual CSV, plain one-header CSV and literal-cell XLSX.
TRA defaults to strict UTF-8 with optional BOM; replacement decoding is not used.
The original has six metadata lines, English headers on line 7, Arabic labels on
line 8, a blank separator on line 9 and 66 data rows. Its declared 68 is reported
as a warning, not repaired by fabricating records. Raw bytes remain unchanged.

Plain CSV/XLSX must use the exact nine RAW headers in
[warehouse mapping order](warehouse.md#source-to-target-columns). Empty records
are skipped; malformed widths/headers are rejected. Excel uses the first sheet
unless `--sheet Traffic` selects a named sheet. Formulas and XLS files are
rejected. Excel numeric cells have already been interpreted by the spreadsheet;
original lexical precision cannot be reconstructed from them.

```text
python -m telecom_pipeline.pipeline path/to/export.xlsx --sheet Traffic
```

Use `--encoding` only for an independently verified alternative encoding.
`validation.py` checks schema/order, required integral keys, project years
1900-2100 and quarters 1-4, and finite nonnegative metrics. Text parsing validates
thousands separators and rejects exponent notation. Normalization uses Decimal,
trims whitespace and insignificant fractional zeros, preserves missing values as
None and keeps zero distinct. Identical normalized records collapse; conflicting
values for the same YEAR/QUARTER reject the entire input.

## History and reruns

`pipeline.py` orchestrates reading, validation and `store.py` persistence; it does
not invoke transformation or warehouse loading. JSON events go to stderr and a
result report to stdout. The ignored `data/ingestion/ingestion.sqlite3` ledger
stores batches, exact normalized record payloads and batch-to-record links.
Record inserts and successful completion commit together; failures roll back
records and record FAILED when the ledger is available.

Rerunning unchanged input with the same state directory creates another batch
report but inserts no duplicate observations. `--state-dir` selects another
location outside the source directory. A fresh/deleted ledger starts independent
history; retain it when deduplication history matters. A later changed observation
is stored separately, not chosen as the latest value for that period. This is
local observation history rather than a warehouse current-state table.
Interrupted processes can leave RUNNING batches; reruns remain deduplicated,
but stale-run recovery is not automatic. Local SQLite coordination is single-host.

## Exact local transformations

```text
python -m telecom_pipeline.transformation data/raw/tra-open-data-traffic.csv
python -m telecom_pipeline.transformation data/raw/tra-open-data-traffic.csv --output data/processed/tra-prepared.json
```

`transformation.py` returns a report with `staging` and `analytics`
business-row lists, quality results, source inspection/hash and separate row
lineage. STAGING has nine current-contract business columns; Analytics adds
QUARTER_START_DATE. Keys are Python integers, metrics Decimal or None, and dates
are calendar-quarter starts. JSON uses exact decimal strings (possibly exponent
notation), ISO dates and nulls. Source text remains preserved in RAW/the CSV.
Local transformations preserve Decimal precision without fixed-point scale
limits. Local acceptance does not certify FLOAT representability or range;
conversion is deferred to warehouse loading.

Lineage retains the first matching source-data ordinal and
SHA256(source_sha256 + ':' + ordinal), keyed by YEAR/QUARTER. The STAGING
source relation is recorded separately. SOURCE_TABLE, ANALYTICS_BATCH_ID and
ANALYTICS_LOADED_AT must come from approved warehouse execution; they are not
fabricated locally. The ten-column Analytics projection is not a complete
thirteen-column load payload. See the [warehouse guide](warehouse.md).

Without `--output`, transformation prints a summary. Identical exports are reused;
different existing content is not overwritten. Output cannot be written inside
the source directory. Choose a new filename for incompatible/partial exports.
Generated outputs and state are ignored by Git and must not contain credentials.

## Tests and evidence

```text
python -m pytest tests -q -p no:cacheprovider
python -m pytest tests/test_incremental_fixture.py -q -p no:cacheprovider
```

Offline verification on 2026-12-05 reported **324 passed, 0 failed, 0 skipped**
and no warnings in `telecom_de`, including static SQL checks. All connections are
mocked. These results do not verify live Snowflake execution. Coverage includes parser
errors, CSV/XLSX handling, NULLs, duplicate/conflicting records, local transactions,
reruns, transformations, classification, FLOAT checks and safe connector errors.

Full historical tests need the exact local CSV, including its recorded checksum;
a newer download is not guaranteed to pass. The three bundled synthetic-fixture
cases need no TRA download and exercise one NEW, one UNCHANGED and one REVISED
quarter against an invented baseline. Their counts do not predict live results.
The historical source remains 66 rows with all 84 missing metrics preserved.
