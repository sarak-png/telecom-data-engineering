# Exact Decimal and FLOAT diagnostics

`telecom_pipeline.precision` contains source-format profiling, metric assessment,
and the read-only snapshot comparison. `float_validation.py` is a small CLI
wrapper; it contains no duplicate numeric or snapshot-validation implementation.
Policy version: `OFFLINE_FLOAT_ASSESSMENT_V2`.

## Exact source comparisons

The incremental classifier compares all seven exact Decimal values by YEAR and
QUARTER. Formatting-only changes compare equal. None remains distinct from zero;
NULL/value transitions are revisions. Source hashes identify the actual file
bytes. No source values are converted to FLOAT for canonical change detection.

`assess_metric(metric, incoming, observed_float, accepted_source=...)` separately
compares incoming and canonical baseline Decimal values when supplied. Without
canonical baseline evidence, matching FLOAT projections cannot establish original
source equality: numeric `source_change` stays UNRESOLVED. No source-value
recovery, quantization or inferred precision grid is implemented.

## FLOAT read-back checks

The confirmed warehouse has nullable FLOAT metrics. The read-only adapter
transports native binary64 values through Decimal(str(float)); this is a shortest
round-trip representation, not recovered source precision. The assessor reports
both the short rendering and exact Decimal.from_float expansion.

| Check | Meaning |
| --- | --- |
| Exact numeric match | Source Decimal equals the observed binary64 value exactly |
| Expected binary representation | Observed FLOAT equals Python's projection of the source, but its exact value differs from that Decimal |
| Projection mismatch | Observed value differs from the expected binary64 projection; even one ULP requires review |
| NULL consistency | NULL/NULL matches; NULL/zero or NULL/value is a discrepancy |
| Overflow / underflow | Source projection exceeds finite binary64 range or a nonzero value projects to zero |

ULP distance is diagnostic information only. There is **no epsilon, ULP allowance,
rounding rule or broader tolerance**. Nonfinite/negative or incorrectly typed
warehouse metrics are rejected. A projection match cannot prove historical source
identity or the original warehouse loading path.

## Execution

Offline profiling, from the repository root in `telecom_de`:

```text
python -m telecom_pipeline.precision data/raw/tra-open-data-traffic.csv
```

Observed decimal-place counts describe formatting only. They are not a TRA
accuracy specification and never establish a tolerance. The original CSV is
excluded from Git; follow the [acquisition guide](../data/raw/README.md).

The [conversion-validation guide](float-conversion-validation.md) documents the
unchanged opt-in live CLI. It uses TELECOM_READONLY and the adapter's fixed SELECT.
No live connection is made by profiling, help, or offline tests. All diagnostic
reports keep `publication_allowed=false`; there is no warehouse writer.

```text
python -m pytest tests/test_precision.py tests/test_float_validation.py tests/test_incremental.py tests/test_snowflake_readonly.py tests/test_warehouse_contract.py -q -p no:cacheprovider
```

## Retired functionality and limits

The experimental DocumentedPrecision class, precision-grid inference, recovered
source values, evidence/approval fields and `precision=` argument were removed.
Earlier implementations are recoverable from the local `backup-original` branch.
No experimental tolerance has been adopted. Authoritative TRA precision and
historical canonical source identity remain unresolved where evidence is absent.
Review discrepancies manually; no conversion policy is silently changed.
