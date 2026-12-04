-- PREPARED ONLY. Execute only after an exact-name existence check and approval.
-- No statement in this script references or changes CUSTOMERS.
CREATE DATABASE IF NOT EXISTS TELECOM_DB;

-- Optional initial setup only; IF NOT EXISTS does not verify existing definitions.
CREATE SCHEMA IF NOT EXISTS TELECOM_DB.RAW;
CREATE SCHEMA IF NOT EXISTS TELECOM_DB.STAGING;
CREATE SCHEMA IF NOT EXISTS TELECOM_DB.ANALYTICS;
