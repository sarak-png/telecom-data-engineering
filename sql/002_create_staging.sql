-- Manual STAGING definition. Snowflake compilation and execution are unverified.
-- Run only if the table is absent; CREATE fails safely if it already exists.
-- All nine columns are nullable, matching the confirmed DESCRIBE contract.
CREATE TABLE TELECOM_DB.STAGING.TRA_TRAFFIC_CLEAN (
    YEAR NUMBER(38,0),
    QUARTER NUMBER(38,0),
    OUTGOING_INT_MIN_M FLOAT,
    INCOMING_INT_MIN_M FLOAT,
    MOBILE_LOCAL_MIN_M FLOAT,
    FIXED_LOCAL_MIN_M FLOAT,
    FIXED_BROADBAND_GB_M FLOAT,
    MOBILE_BROADBAND_GB_M FLOAT,
    INTERNET_CAPACITY_MBPS FLOAT
)
COMMENT = 'Validated TRA quarterly source values; preserve unavailable metrics as NULL';
