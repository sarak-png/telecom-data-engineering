# Oman Telecom Data Engineering Pipeline

A data engineering project using Python, SQL, and Snowflake to process and organize quarterly telecommunications data in Oman.

## Project Overview

The project focuses on building a structured data pipeline, starting from raw CSV files through data validation, transformation, and data warehousing.

It also includes incremental change detection to identify new and updated records without reprocessing unchanged data.

## Dataset

The dataset contains quarterly telecommunications statistics attributed to the Telecommunications Regulatory Authority (TRA) in Oman.

- Period: 2010 Q1 – 2026 Q2
- Records: 66
- Columns: 9
- Source: [TRA Open Data](https://tra.gov.om/open-data/traffic?lang=ar)

The data includes international and local call traffic, broadband consumption, and internet capacity.

The original CSV is not included in this repository because the provenance of the exact local export has not been verified. See the [data source guide](data/raw/README.md).

## Tech Stack

- Python and Pandas
- SQL
- Snowflake
- SQLite
- Pytest

## Pipeline Architecture

```mermaid
flowchart TD
    A[TRA CSV] --> B[Python Ingestion]
    B --> C[Data Validation]
    C --> D[Data Transformation]
    A -->|Manual Load| E[Snowflake RAW]
    E -->|SQL| F[Snowflake STAGING]
    F -->|SQL| G[Snowflake ANALYTICS]
    C --> H[Incremental Change Detection]
    G -->|Read Only| H
```

## Data Processing

The Python pipeline handles:

- CSV and Excel file ingestion.
- Schema and numeric validation.
- Missing values and duplicate records.
- Data normalization and transformation.
- Source tracking and local batch history.

Local transformations use the current warehouse column names in `staging` and
`analytics` business projections while retaining exact Decimal values and NULLs.
File/row lineage is separate; warehouse execution metadata and FLOAT conversion
remain deferred. See the [transformation guide](docs/local-preparation.md).

Essential FLOAT diagnostics live in `precision.py`; the existing
`float_validation` CLI remains available. Diagnostics distinguish exact source
comparisons from binary64 projection checks, without tolerances or source-value
recovery. Connection configuration and sanitized SELECT diagnostics replace the
retired standalone authentication/database-discovery utilities.

## Snowflake Data Warehouse

The warehouse is organized into three layers:

| Layer | Purpose |
|---|---|
| RAW | Store original source values |
| STAGING | Clean and standardize data |
| ANALYTICS | Store quarterly facts and analytical views |

The analytics layer includes a quarterly fact table, a yearly summary view, and a data coverage view.

Warehouse loading and SQL transformations are executed manually.

The [ordered SQL workflow](docs/sql-index.md) includes current-contract STAGING
creation and guarded insert-only loading drafts. They require manual review and
separate execution approval. The historical Analytics loader remains limited to
the original 66-period snapshot; it is not a future-quarter publisher.

## Incremental Processing

Incoming records are compared using Year and Quarter as a composite key.

Each record is classified as:

- **NEW:** A new quarterly record.
- **UNCHANGED:** An existing record with identical values.
- **REVISED:** An existing record with updated values.
- **CONFLICTING_DUPLICATE:** Multiple conflicting records for the same period.

SQLite tracks simple local ingestion history and deduplicated observations.
Incremental comparisons report revised quarters and changed metrics for manual
review using `REQUIRES_REVIEW`; there is no approval registry or publication
planner. Snowflake comparisons are read-only. The retired framework remains
available on the local `backup-original` branch.

## Project Structure

```text
telecom-data-engineering/
├── config/
├── data/
├── telecom_pipeline/
├── sql/
├── tests/
├── docs/
├── requirements.txt
├── requirements-snowflake.txt
├── .env.example
├── .gitignore
└── README.md
```

## Getting Started

Create and activate a Python environment:

```bash
conda create --name telecom_de python=3.11 pip
conda activate telecom_de
pip install -r requirements-snowflake.txt
```

After obtaining the source dataset, place it in `data/raw/` and run:

```bash
python -m telecom_pipeline.ingestion data/raw/tra-open-data-traffic.csv
```

Run the local ingestion pipeline:

```bash
python -m telecom_pipeline.pipeline data/raw/tra-open-data-traffic.csv
```

## Testing and Results

- 66 quarterly records processed.
- 84 missing metric values identified and preserved.
- No duplicate period keys in the historical dataset.
- 324 offline tests passed on 2026-12-05 in `telecom_de`, including static SQL checks. All Snowflake connections in tests are mocked.

The synthetic incremental test can be run without the original dataset:

```bash
python -m pytest tests/test_incremental_fixture.py -q
```

Some tests require the original historical CSV.

Run all retained offline tests (Snowflake connections are mocked):

```bash
python -m pytest tests -q -p no:cacheprovider
```

Python provides no Snowflake writer. Warehouse loading remains a manual SQL workflow.

## Future Improvements

- Automated incremental loading into Snowflake.
- Pipeline scheduling and orchestration.
- Monitoring and failure notifications.
- Improved dataset reproducibility.

## Documentation

Additional implementation details and technical guides are available in the [docs](docs/README.md) directory.

## Licensing

No software license is included. Third-party datasets remain subject to their original usage and attribution terms.