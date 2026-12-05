# Oman Telecom Data Engineering Pipeline

A Python, SQL and Snowflake portfolio project for preserving, validating and
organizing quarterly telecom statistics attributed to Oman's Telecommunications
Regulatory Authority (TRA). The focus is reliable data processing and clear
warehouse contracts.

Python automates local ingestion, validation and exact-value transformations.
Warehouse loading is manual. Optional Snowflake comparisons use a fixed SELECT
to detect changes; **automatic Snowflake publication and scheduling are not implemented**.

```mermaid
flowchart LR
    CSV[TRA CSV] --> Local[Local Python processing]
    Local --> Ledger[SQLite history and local exports]
    CSV -->|Manual import| RAW[RAW]
    RAW -->|Manual SQL| STAGING[STAGING]
    STAGING -->|Snapshot load| ANALYTICS[ANALYTICS]
    CSV --> Compare[Incremental comparison]
    ANALYTICS -->|Read only| Compare
```

The reference dataset contains **66 quarters, 2010 Q1-2026 Q2**, nine
columns and seven metrics. Its 84 missing measurements remain NULL, distinct from
zero. The original CSV is excluded from Git because the exact export's acquisition
provenance is unresolved. Follow the [dataset guide](data/raw/README.md); a fresh
clone cannot reproduce source-dependent tests without the exact historical file.
The included synthetic fixture is labeled engineering data, not real TRA measurements.

The stack is **Python 3.11, Pandas, OpenPyXL, SQL, Snowflake, SQLite and Pytest**.
Code lives in `telecom_pipeline/`, warehouse metadata in `config/`, manual SQL in
`sql/`, and offline tests in `tests/`.

## Run locally

Use Anaconda Prompt from the repository root. Reuse `telecom_de` if present;
create it only if absent:

```text
conda env list
conda create --name telecom_de python=3.11 pip
conda activate telecom_de
python -m pip install -r requirements-snowflake.txt
```

The dependency file includes the core requirements and the connector needed by
mocked offline tests. After acquiring `data/raw/tra-open-data-traffic.csv`:

```text
python -m telecom_pipeline.ingestion data/raw/tra-open-data-traffic.csv
python -m telecom_pipeline.pipeline data/raw/tra-open-data-traffic.csv
python -m telecom_pipeline.transformation data/raw/tra-open-data-traffic.csv
python -m pytest tests -q -p no:cacheprovider
```

These commands do not connect to Snowflake. Ingestion creates ignored local
SQLite state; transformation prints a summary unless an output is requested.
Without the original CSV, run the bundled synthetic scenario instead:

```text
python -m pytest tests/test_incremental_fixture.py -q -p no:cacheprovider
```

## Verified results and limits

Offline verification on **2026-12-05** in `telecom_de` reported
**324 passed, 0 failed, 0 skipped**, with no warnings. It included static SQL checks
and mocked connections. The historical source retained 66 valid records, all 84
missing metrics, no duplicate period keys and 66 UNCHANGED results on self-comparison.
These offline results do not establish live Snowflake execution.

**STAGING creation/loading SQL has not been compiled or executed against
Snowflake.** STAGING validates and standardizes RAW values for Analytics. The
Analytics loader accepts only the 66-period reference snapshot and its fixed NULL
baseline. Future quarters require separately reviewed Analytics loading changes.
FLOAT read-back is approximate and cannot recover
original source precision; no comparison tolerance is enabled.

## Guides

- [Local pipeline](docs/pipeline.md): readers, validation, transformations, history and tests.
- [Warehouse](docs/warehouse.md): confirmed schema, recorded validation and manual SQL order.
- [Incremental detection](docs/incremental.md): modes, manual review, authentication and FLOAT checks.
- [Dataset](data/raw/README.md): attribution, acquisition and redistribution limitations.

No software license is included; third-party dataset usage and attribution terms
remain separate.
