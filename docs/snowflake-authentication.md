# Private Snowflake connection setup

`snowflake_config.py` owns environment-based authentication options and identifier
validation. `snowflake_readonly.py` owns the fixed SELECT, opt-in connection,
resource cleanup and redacted diagnostics. The separate authentication and
database-discovery utilities were retired; there is no SHOW DATABASES workflow
or password-prompt CLI. The historical source remains on `backup-original`.

## Existing Google/Microsoft OAuth configuration

Use your existing working account configuration and already-granted TELECOM_READONLY
role. No authentication integration, role, policy or grant is created by this code.
Set account/user variables privately in your own terminal. `.env.example` is a
reference template and is not loaded automatically. Never print connection options
or commit credentials, tokens, private keys or environment files.

Example in PowerShell, after configuring private account/user variables:

```powershell
conda activate telecom_de
$env:SNOWFLAKE_ROLE = 'TELECOM_READONLY'
$env:SNOWFLAKE_AUTHENTICATOR = 'OAUTH_AUTHORIZATION_CODE'
$env:SNOWFLAKE_WAREHOUSE = 'SNOWFLAKE_LEARNING_WH'
$env:SNOWFLAKE_DATABASE = 'TELECOM_DB'
python -m telecom_pipeline.readonly_dry_run data/raw/tra-open-data-traffic.csv --input-mode FULL_SNAPSHOT --live-read-only --diagnostics
```

This is an optional **manual** live read, not an offline setup/test command.
The fixed SELECT checks actual fact-table access while connecting. Reading a
suspended warehouse may resume it and incur compute charges. Review only the
sanitized diagnostic labels; raw connector messages can contain private details.

The existing OAuth configuration uses LOCAL_APPLICATION, PKCE and disabled
credential caching. Privileged OAuth roles are rejected instead of weakening
account policies. Its availability still depends on your existing account setup;
Google/Microsoft Snowsight sign-in alone does not prove connector compatibility.
See Snowflake's [local OAuth documentation](https://docs.snowflake.com/en/user-guide/oauth-local-applications)
and [OAuth restrictions](https://docs.snowflake.com/en/user-guide/oauth-snowflake-overview).

## Other existing authentication methods

Connection configuration continues to support externalbrowser for an existing
compatible SSO setup, SNOWFLAKE_JWT with an existing private-key file, and
snowflake/username_password_mfa where already enabled. Password methods require
SNOWFLAKE_PASSWORD supplied privately, or an existing caller-provided password
callback to `connection_options()`. The removed CLI's hidden terminal prompt is
not replaced. No password/token should appear in a shell command, documentation,
Git-tracked file or report. Existing key-file/passphrase variables are listed in
`.env.example`; this guide does not create keys or change authentication policies.

Authentication configuration, identifier checks, credential handling, OAuth role
restrictions and adapter redaction are covered by retained offline tests. No
successful live authentication is implied by those mocked checks. Use the
[read-only guide](snowflake-readonly-dry-run.md) for report interpretation.
