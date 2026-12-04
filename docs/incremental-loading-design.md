# Incremental change detection

This project compares quarterly observations; it does not publish updates.
Warehouse loading remains a separately reviewed manual SQL workflow.

## Keys and values

The business key is YEAR + QUARTER. All seven metrics participate in exact
Decimal comparisons. The warehouse contract supplies RAW/STAGING column mappings.
Shared validation requires integral years 1900-2100 and quarters 1-4, finite
nonnegative metrics, and complete nine-field records. These year bounds are
project rules, not official TRA limits or a fixed historical coverage window.

Canonical inputs accept source strings, integers, Decimal values, None and
pandas.NA. Binary floats are rejected. Source-frame validation retains its own
text/missing-cell boundary. Whitespace, valid thousands separators and insignificant
decimal zeros normalize without rounding. NULL stays distinct from zero;
NULL-to-value and value-to-NULL transitions are revisions.

## Input modes

- FULL_SNAPSHOT must include every existing baseline key.
- QUARTER_DELTA may omit existing quarters outside the incoming file.
- Both modes check continuity of the combined baseline/incoming calendar.
- The Python API's optional `declared_periods` checks the exact intended input
  scope; omitted scope cannot identify an otherwise valid unintended quarter.
- The original 66 periods, 2010 Q1 through 2026 Q2, remain a regression baseline,
  not a fixed limit for future data.

## Classification and manual review

| Classification | Meaning |
| --- | --- |
| NEW | Incoming key is absent from the baseline |
| UNCHANGED | Key and all seven canonical metric values match |
| REVISED | An existing key has at least one changed metric |
| CONFLICTING_DUPLICATE | Incoming rows have the same key but different values |

Identical incoming duplicates collapse and are counted. Duplicate keys in the
existing baseline are rejected. Conflicting incoming rows produce REJECTED_CONFLICT;
missing/out-of-scope periods or calendar gaps produce REJECTED_SCOPE.
Otherwise, revisions produce REQUIRES_REVIEW with `requires_review=true`.
READY means no conflict, scope issue or revision was found. Neither status
executes or authorizes a write. Mixed NEW/REVISED input remains visible in the
report for manual inspection; no batch is persisted, approved or published.

`classify_records(incoming, baseline, input_mode=...)` is an in-memory API.
Results retain changed metric names, before-values, candidates and source
ordinals. Canonical payload hashes are deterministic and ignore input formatting.
The same inputs reproduce the same classifications; once a NEW record is present
in the supplied baseline it compares UNCHANGED. No durable publication checkpoint
or automatic warehouse rerun guarantee is implied.

## Read-only warehouse comparison

The [dry-run guide](snowflake-readonly-dry-run.md) documents the opt-in fixed-SELECT
CLI. Source SHA-256 identifies the exact parsed file bytes; the report also
fingerprints the observed warehouse snapshot and records read timestamps.
Snowflake FLOAT metrics are transported as Decimal(str(float)), which does not
recover their original decimal precision. UNCHANGED therefore indicates comparison
representation equality, not proof of original source identity. Consult the
[FLOAT policy](float-precision-policy.md) and [conversion checks](float-conversion-validation.md).

Revised periods and changed metrics require manual source/warehouse review.
There is no reviewer database, approval workflow, MERGE planner or automatic
write-back. Synthetic fixtures remain engineering examples and must not be loaded
into the real warehouse. Local ingestion history remains independently implemented
by [store.py](../telecom_pipeline/store.py), as described in the
[ingestion guide](phase2-ingestion.md).

## Historical implementation

The retired approval/publication framework and its tests/designs remain available
on the local `backup-original` branch. They are not duplicated in this branch.
The [documentation index](README.md) explains the current scope and recovery of
historical source through Git without switching branches.
