# Incremental detection and read-only diagnostics

`incremental.py` compares all seven metrics using YEAR + QUARTER. Canonical inputs
are exact source strings, integers, Decimal values, None or pandas.NA; binary
floats are rejected. Shared rules require complete nine-field records, years
1900-2100, quarters 1-4 and finite nonnegative values. These are project limits,
not official TRA date bounds or a fixed 66-row requirement for future inputs.

## Classification and scope

- NEW: the incoming key is absent from the supplied baseline.
- UNCHANGED: the key and all seven canonical values match.
- REVISED: at least one existing metric changes, including NULL/value transitions.
- CONFLICTING_DUPLICATE: incoming rows share a key but have different values.

Formatting-only changes compare equal. Identical incoming duplicates collapse
and are counted; duplicate baseline keys are rejected. FULL_SNAPSHOT must include
all baseline keys. QUARTER_DELTA may omit existing quarters. Both check continuity
of the combined calendar. The Python API's optional `declared_periods` checks an
exact intended input scope; the CLI has no corresponding scope argument.

Conflicts produce REJECTED_CONFLICT; missing/unexpected periods or gaps produce
REJECTED_SCOPE. Otherwise revisions produce REQUIRES_REVIEW and
`requires_review=true`; READY means no such issue was detected. Revised periods
and changed metrics are reported for manual review without warehouse write-back.
The same inputs reproduce classifications;
a NEW record becomes UNCHANGED once supplied in the baseline. This is not a
durable warehouse publication checkpoint. Local ingestion history is separate
in [store.py](../telecom_pipeline/store.py).

## Authentication and an optional manual read

`snowflake_config.py` reads environment variables; `.env.example` is a reference,
not automatically loaded. Configure SNOWFLAKE_ACCOUNT and SNOWFLAKE_USER privately
in your terminal. Account/user identifiers, passwords, tokens and private keys
must not appear in Git, diagnostic output or shared logs.

Use an existing working OAuth setup and an already-granted TELECOM_READONLY role
with warehouse/database/schema USAGE and fact-table SELECT access. No role,
grant, integration or authentication-policy changes are made by this project.
In Anaconda Prompt, after configuring the private account/user variables:

```bat
set "SNOWFLAKE_ROLE=TELECOM_READONLY"
set "SNOWFLAKE_AUTHENTICATOR=OAUTH_AUTHORIZATION_CODE"
set "SNOWFLAKE_WAREHOUSE=SNOWFLAKE_LEARNING_WH"
set "SNOWFLAKE_DATABASE=TELECOM_DB"
python -m telecom_pipeline.readonly_dry_run data/raw/tra-open-data-traffic.csv --input-mode FULL_SNAPSHOT --live-read-only --diagnostics
```

This command is optional and live; do not include it in offline verification.
For a genuine quarter-only CSV, select QUARTER_DELTA. The classifier validates
input before connecting. The adapter issues one fixed, contract-derived SELECT
of keys/seven metrics, rejects duplicate/invalid warehouse results, fingerprints
the observation and closes resources. It has no arbitrary SQL or write API.
Reads can resume a warehouse and incur compute charges. Revised results never
publish updates; review them against the source and warehouse history manually.

The existing OAuth configuration uses LOCAL_APPLICATION, PKCE and disabled
credential caching. Privileged OAuth roles are rejected. Google/Microsoft
Snowsight sign-in alone does not prove connector compatibility. Existing supported
alternatives remain externalbrowser, SNOWFLAKE_JWT and password/MFA methods; see
[environment variables](../.env.example). Passwords require a privately supplied
environment value or a caller-provided callback. Connection setup does not create
keys, tokens or authentication policies.

Use `--diagnostics` for sanitized stage/category hints: configuration, authentication,
authorization, warehouse/object access, SELECT execution, fetch or result validation.
Raw connector messages and connection options are not printed. Check access in
your private Snowflake session without weakening policies. Offline mocks do not
prove current live authentication. The CLI returns 0 for a produced report,
including revisions, 2 for missing opt-in/rejected scope or conflicts, and 1 for
runtime/input/configuration failures. Missing opt-in makes no connection.

## FLOAT checks

Canonical source comparisons use Decimal equality without rounding. Warehouse
FLOAT results are transported as Decimal(str(float)), a shortest round-trip
representation that cannot recover original source precision. UNCHANGED in the
live comparison therefore means representation equality, not historical source
identity. Distinct exact decimals can project to the same FLOAT.

`precision.py` owns source-format profiling, exact-source assessment and snapshot
checks; `float_validation.py` provides the command-line interface. Profile locally:

```text
python -m telecom_pipeline.precision data/raw/tra-open-data-traffic.csv
```

Observed decimal places describe formatting, not authoritative accuracy or a
tolerance. With the existing private connection configuration above, the optional
manual conversion check is:

```text
python -m telecom_pipeline.float_validation data/raw/tra-open-data-traffic.csv --live-read-only --diagnostics
```

The check distinguishes EXACT_NUMERIC_MATCH from EXPECTED_BINARY_REPRESENTATION:
1.25 is exactly representable; 0.1 is not, even when its short rendering matches.
It reports NULL_MISMATCH, UNEXPLAINED_FLOAT_MISMATCH, overflow/underflow and missing
periods, and lists extra warehouse periods separately. Every source metric is
checked; the original snapshot gives 462 checks, including 84 NULL states.
The report retains representative samples and discrepancies for review.

There is no epsilon, ULP allowance, precision-grid inference or recovered source
value. Even a one-ULP projection mismatch requires review. NULL never equals zero;
nonfinite/negative or incorrectly typed warehouse values are rejected. Exact
source equality without a canonical baseline remains unresolved even when the
FLOAT projection agrees. Diagnostic policy is OFFLINE_FLOAT_ASSESSMENT_V2, with
`publication_allowed=false`; the live classifier's representation is FLOAT_TEXT_V1.

The conversion CLI returns 0 for PROJECTION_CHECKS_PASSED, 2 for REQUIRES_REVIEW
and 1 for a sanitized error. A passed projection check cannot prove the original
load path or certify [STAGING SQL](warehouse.md#manual-execution-order).
Automatic Snowflake writes and scheduling remain unimplemented.
