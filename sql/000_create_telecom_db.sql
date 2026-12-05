-- Manual setup. Check existing object names and obtain approval before execution.
-- All object references are scoped to TELECOM_DB.
CREATE DATABASE IF NOT EXISTS TELECOM_DB;

-- Optional initial setup only; IF NOT EXISTS does not verify existing definitions.
CREATE SCHEMA IF NOT EXISTS TELECOM_DB.RAW;
CREATE SCHEMA IF NOT EXISTS TELECOM_DB.STAGING;
CREATE SCHEMA IF NOT EXISTS TELECOM_DB.ANALYTICS;
