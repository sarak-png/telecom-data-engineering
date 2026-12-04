# Documentation index

Start with the [project overview](../README.md), [warehouse contract](warehouse-contract.md)
and [SQL index](sql-index.md). The simplified project provides source ingestion,
validation, exact local transformations, incremental classification and opt-in
Snowflake SELECT comparisons. SQLite supplies simple local ingestion history.
Warehouse loading is manual; automatic incremental writes and scheduling are not implemented.

## Current guides

| Guide | Scope |
| --- | --- |
| [Dataset acquisition](../data/raw/README.md) | Source, attribution, unresolved exact-export provenance and excluded local CSV |
| [Ingestion](phase2-ingestion.md) | CSV/XLSX readers, validation, local ledger and logs |
| [Local transformations](local-preparation.md) | Version-2 business projections and separate lineage; earlier evidence retained below |
| [Warehouse contract](warehouse-contract.md) | Confirmed objects, types and remaining legacy mismatches |
| [Incremental detection](incremental-loading-design.md) | Composite keys, snapshot/delta modes and manual revision review |
| [Snowflake authentication](snowflake-authentication.md) | Environment-based connection setup; standalone authentication/discovery CLIs retired |
| [Read-only comparison](snowflake-readonly-dry-run.md) | Fixed SELECT, JSON reports and sanitized diagnostics |
| [FLOAT policy](float-precision-policy.md) | Exact Decimal/projection checks, no tolerances or grid recovery |
| [FLOAT conversion checks](float-conversion-validation.md) | Optional manual read-only diagnostics; no tolerance adoption |
| [Source inspection](tra-source-inspection.md) | Original CSV layout and historical manual RAW setup |
| [Manual quality findings](manual-data-quality-validation.md) | Recorded 66-period baseline and NULL preservation |
| [SQL index](sql-index.md) | Ordered manual workflow, new STAGING drafts, preserved snapshot load and retired-workflow history |

## Historical and legacy references

These documents retain dated evidence rather than instructions to repeat all earlier work:

- [Dedicated environment](telecom-de-environment.md): original setup/VS Code notes; use the root README for current setup.
- [Analytics proposal](analytics-layer-proposal.md): original proposal with later schema revision.
- [Analytics SQL review](analytics-sql-review.md): rationale for preserved historical snapshot SQL.
- [Phase 1 verification](archive/phase1-verification.md).
- [Phase 2 verification](archive/phase2-verification.md).
- [Phase 3 verification](archive/phase3-verification.md).

Dated test results describe their original scope; use the current root README's
offline command. The legacy live-write test has been retired. The old approval
registry, publication plans, recovery framework and dedicated guides/tests were
retired during simplification. They remain on the local `backup-original` branch,
not in another copy under this documentation tree. Inspect original source without
changing the working branch, for example:

```text
git show backup-original:telecom_pipeline/batch_control.py
git show backup-original:telecom_pipeline/merge_planning.py
```

These commands only display historical source. The retained precision/validation
reports still use `publication_allowed=false`; no current workflow approves or
publishes warehouse updates. The older RAW/OPS executor, its five SQL scripts
and live-write test are also retired. Current Python Snowflake workflows provide read-only access only.
