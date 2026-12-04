"""Offline authentication configuration, identifier security and credential checks."""

import pytest

from telecom_pipeline.snowflake_config import connection_options, identifier, project_database


def settings():
    return {f"SNOWFLAKE_{key}": value for key, value in {
        "ACCOUNT": "example-account", "USER": "example-user", "ROLE": "LOADER_ROLE",
        "WAREHOUSE": "EXISTING_WH", "DATABASE": "TELECOM_DE", "AUTHENTICATOR": "externalbrowser",
    }.items()}


def test_environment_authentication():
    env = settings()
    assert connection_options(env)["authenticator"] == "externalbrowser"
    assert "password" not in connection_options(env)
    assert connection_options(env)["client_store_temporary_credential"] is False
    env.update(SNOWFLAKE_AUTHENTICATOR="snowflake", SNOWFLAKE_PASSWORD="synthetic-test-secret")
    assert connection_options(env)["password"] == "synthetic-test-secret"
    env.update(SNOWFLAKE_AUTHENTICATOR="SNOWFLAKE_JWT", SNOWFLAKE_PRIVATE_KEY_FILE="example.p8",
               SNOWFLAKE_PRIVATE_KEY_PASSWORD="synthetic-passphrase")
    options = connection_options(env)
    assert options["private_key_password"] == "synthetic-passphrase"
    assert "password" not in options


@pytest.mark.parametrize("auth", ["snowflake", "SNOWFLAKE_JWT", "unsupported"])
def test_missing_auth_credentials(auth):
    env = settings()
    env["SNOWFLAKE_AUTHENTICATOR"] = auth
    with pytest.raises(ValueError):
        connection_options(env)


def test_missing_environment():
    with pytest.raises(ValueError, match="SNOWFLAKE_ACCOUNT"):
        connection_options({})


@pytest.mark.parametrize("value", ["DB; DROP DATABASE X", "DB.NAME", '"Mixed Case"', "", "x--"])
def test_identifier_rejects_sql_injection(value):
    with pytest.raises(ValueError):
        identifier(value)


def test_discovery_connection_omits_missing_database_context():
    env = settings()
    env["SNOWFLAKE_DATABASE"] = "TELECOM_DB"
    options = connection_options(env, include_database=False)
    assert "database" not in options
    assert options["authenticator"] == "externalbrowser"


@pytest.mark.parametrize("target", ["CUSTOMERS", "customers"])
def test_customers_database_is_protected(target):
    with pytest.raises(ValueError, match="protected"):
        project_database(target)


def test_local_oauth_is_secretless_and_uses_pkce():
    environment = settings()
    environment.update(SNOWFLAKE_AUTHENTICATOR="OAUTH_AUTHORIZATION_CODE", SNOWFLAKE_ROLE="SYSADMIN")
    options = connection_options(environment, include_database=False)
    assert options["oauth_client_id"] == "LOCAL_APPLICATION"
    assert options["oauth_disable_pkce"] is False
    assert options["client_store_temporary_credential"] is False
    assert "oauth_client_secret" not in options
    assert "password" not in options
    assert "database" not in options


@pytest.mark.parametrize("role", ["ACCOUNTADMIN", "SECURITYADMIN", "ORGADMIN", "GLOBALORGADMIN"])
def test_local_oauth_does_not_bypass_privileged_role_restrictions(role):
    environment = settings()
    environment.update(SNOWFLAKE_AUTHENTICATOR="OAUTH_AUTHORIZATION_CODE", SNOWFLAKE_ROLE=role)
    with pytest.raises(ValueError, match="non-privileged"):
        connection_options(environment)


def test_password_callback_keeps_credentials_out_of_environment_and_output(capsys):
    environment = settings()
    environment["SNOWFLAKE_AUTHENTICATOR"] = "username_password_mfa"
    options = connection_options(environment, include_database=False,
                                 password_prompt=lambda _: "synthetic-private-password")
    assert options["password"] == "synthetic-private-password"
    assert options["client_store_temporary_credential"] is False
    assert "database" not in options
    assert "SNOWFLAKE_PASSWORD" not in environment
    output = capsys.readouterr()
    assert output.out == output.err == ""



def test_browser_configuration_does_not_invoke_password_callback():
    def forbidden(_):
        pytest.fail("Browser authentication must not request a password")
    options = connection_options(settings(), password_prompt=forbidden)
    assert "password" not in options
