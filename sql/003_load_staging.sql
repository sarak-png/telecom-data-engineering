-- Manual STAGING load. Execute as one complete block only after approval.
-- Snowflake compilation and execution are unverified.
-- Set expected_source_rows to the reviewed RAW input count (66 for the original file).
-- RAW must contain data records only; metadata and bilingual headers are not records.
-- Pause ALL RAW/STAGING writers; use a fresh worksheet transaction.
-- This is a manual insert-only STAGING load, not an automatic incremental publisher.
-- Decimal text stays in RAW; FLOAT here is the confirmed warehouse representation.
EXECUTE IMMEDIATE $$
DECLARE
    invalid_source EXCEPTION (-20011, 'RAW structure, values, keys or expected count failed validation');
    invalid_target EXCEPTION (-20012, 'Existing STAGING keys or metrics failed validation');
    reconciliation_failed EXCEPTION (-20013, 'STAGING conflicts with RAW or load reconciliation failed');
    active_transaction EXCEPTION (-20014, 'Finish the existing worksheet transaction first');
    expected_source_rows INTEGER DEFAULT NULL; -- REQUIRED: replace NULL with approved count.
    source_rows INTEGER;
    source_nulls INTEGER;
    invalid_count INTEGER;
    before_count INTEGER;
    after_count INTEGER;
    inserted_count INTEGER;
    existing_transaction NUMBER(38,0);
    transaction_started BOOLEAN DEFAULT FALSE;
    result OBJECT;
BEGIN
    SELECT CURRENT_TRANSACTION() INTO :existing_transaction;
    IF (existing_transaction IS NOT NULL) THEN
        RAISE active_transaction;
    END IF;
    IF (expected_source_rows IS NULL OR expected_source_rows <= 0) THEN
        RAISE invalid_source;
    END IF;
    BEGIN TRANSACTION;
    transaction_started := TRUE;

    SELECT COUNT(*) INTO :source_rows FROM TELECOM_DB.RAW.TRA_TRAFFIC_SOURCE;
    IF (source_rows <> expected_source_rows) THEN
        RAISE invalid_source;
    END IF;

    -- Check lexical structure BEFORE casts. Only NULL/empty metrics are missing.
    -- Keys allow integral decimal formatting; e.g. "2,026.00" and "2.00".
    WITH source_cells AS (
        SELECT SOURCE_COLUMN, NULLIF(TRIM(SOURCE_VALUE), '') AS CELL_TEXT
        FROM TELECOM_DB.RAW.TRA_TRAFFIC_SOURCE
        UNPIVOT INCLUDE NULLS (SOURCE_VALUE FOR SOURCE_COLUMN IN (
            "Year",
            "Quarter",
            "Outgoing International Minutes Million",
            "Incoming International Minutes Million",
            "Mobile Local Minutes Million",
            "Fixed Local Minutes Million",
            "Fixed Broadband Consumption Million Gb",
            "Mobile Broadband Consumption Million Gb",
            "International Internet Capacity Mbps"
        ))
    )
    SELECT COUNT(*) INTO :invalid_count FROM source_cells
    WHERE (SOURCE_COLUMN IN ('Year', 'Quarter') AND
           (CELL_TEXT IS NULL OR NOT REGEXP_LIKE(CELL_TEXT,
            '([0-9]+|[0-9]{1,3}(,[0-9]{3})+)([.]0+)?')))
       OR (SOURCE_COLUMN NOT IN ('Year', 'Quarter') AND CELL_TEXT IS NOT NULL
           AND NOT REGEXP_LIKE(CELL_TEXT,
            '([0-9]+|[0-9]{1,3}(,[0-9]{3})+)([.][0-9]+)?'));
    IF (invalid_count <> 0) THEN
        RAISE invalid_source;
    END IF;

    -- Fractional keys were rejected above: scale-zero conversion cannot round them.
    SELECT COUNT(*) INTO :invalid_count FROM TELECOM_DB.RAW.TRA_TRAFFIC_SOURCE
    WHERE TO_NUMBER(REPLACE(TRIM("Year"), ',', ''), 38, 0) NOT BETWEEN 1900 AND 2100
       OR TO_NUMBER(REPLACE(TRIM("Quarter"), ',', ''), 38, 0) NOT BETWEEN 1 AND 4;
    IF (invalid_count <> 0) THEN
        RAISE invalid_source;
    END IF;
    SELECT COUNT(*) INTO :invalid_count FROM (
        SELECT TO_NUMBER(REPLACE(TRIM("Year"), ',', ''), 38, 0),
               TO_NUMBER(REPLACE(TRIM("Quarter"), ',', ''), 38, 0)
        FROM TELECOM_DB.RAW.TRA_TRAFFIC_SOURCE GROUP BY 1, 2 HAVING COUNT(*) > 1
    );
    IF (invalid_count <> 0) THEN
        RAISE invalid_source;
    END IF;

    -- Strict conversion throws on invalid input/range; never TRY-cast to NULL.
    -- Also reject nonfinite projections and nonzero text that underflows to zero.
    WITH metric_cells AS (
        SELECT NULLIF(TRIM(SOURCE_VALUE), '') AS CELL_TEXT
        FROM TELECOM_DB.RAW.TRA_TRAFFIC_SOURCE
        UNPIVOT INCLUDE NULLS (SOURCE_VALUE FOR SOURCE_COLUMN IN (
            "Outgoing International Minutes Million",
            "Incoming International Minutes Million",
            "Mobile Local Minutes Million",
            "Fixed Local Minutes Million",
            "Fixed Broadband Consumption Million Gb",
            "Mobile Broadband Consumption Million Gb",
            "International Internet Capacity Mbps"
        ))
    ), projections AS (
        SELECT CELL_TEXT, TO_DOUBLE(REPLACE(CELL_TEXT, ',', '')) AS METRIC_VALUE
        FROM metric_cells
    )
    SELECT COUNT(CASE WHEN METRIC_VALUE IN ('NaN'::FLOAT, 'inf'::FLOAT, '-inf'::FLOAT)
                           OR (METRIC_VALUE = 0 AND REGEXP_LIKE(CELL_TEXT, '.*[1-9].*'))
                      THEN 1 END),
           COUNT(*) - COUNT(CELL_TEXT)
    INTO :invalid_count, :source_nulls FROM projections;
    IF (invalid_count <> 0) THEN
        RAISE invalid_source;
    END IF;

    SELECT COUNT(*) INTO :before_count FROM TELECOM_DB.STAGING.TRA_TRAFFIC_CLEAN;
    SELECT COUNT(*) INTO :invalid_count FROM TELECOM_DB.STAGING.TRA_TRAFFIC_CLEAN
    WHERE YEAR IS NULL OR QUARTER IS NULL
       OR YEAR NOT BETWEEN 1900 AND 2100 OR QUARTER NOT BETWEEN 1 AND 4;
    IF (invalid_count <> 0) THEN
        RAISE invalid_target;
    END IF;
    SELECT COUNT(*) INTO :invalid_count FROM (
        SELECT YEAR, QUARTER FROM TELECOM_DB.STAGING.TRA_TRAFFIC_CLEAN
        GROUP BY YEAR, QUARTER HAVING COUNT(*) > 1
    );
    IF (invalid_count <> 0) THEN
        RAISE invalid_target;
    END IF;
    SELECT COUNT(*) INTO :invalid_count FROM TELECOM_DB.STAGING.TRA_TRAFFIC_CLEAN
    UNPIVOT INCLUDE NULLS (METRIC_VALUE FOR METRIC_NAME IN (
        OUTGOING_INT_MIN_M, INCOMING_INT_MIN_M, MOBILE_LOCAL_MIN_M,
        FIXED_LOCAL_MIN_M, FIXED_BROADBAND_GB_M, MOBILE_BROADBAND_GB_M,
        INTERNET_CAPACITY_MBPS
    ))
    WHERE METRIC_VALUE < 0 OR METRIC_VALUE IN ('NaN'::FLOAT, 'inf'::FLOAT, '-inf'::FLOAT);
    IF (invalid_count <> 0) THEN
        RAISE invalid_target;
    END IF;

    MERGE INTO TELECOM_DB.STAGING.TRA_TRAFFIC_CLEAN AS t
    USING (
        SELECT TO_NUMBER(REPLACE(TRIM("Year"), ',', ''), 38, 0) AS YEAR,
               TO_NUMBER(REPLACE(TRIM("Quarter"), ',', ''), 38, 0) AS QUARTER,
               TO_DOUBLE(REPLACE(NULLIF(TRIM("Outgoing International Minutes Million"), ''), ',', '')) AS OUTGOING_INT_MIN_M,
               TO_DOUBLE(REPLACE(NULLIF(TRIM("Incoming International Minutes Million"), ''), ',', '')) AS INCOMING_INT_MIN_M,
               TO_DOUBLE(REPLACE(NULLIF(TRIM("Mobile Local Minutes Million"), ''), ',', '')) AS MOBILE_LOCAL_MIN_M,
               TO_DOUBLE(REPLACE(NULLIF(TRIM("Fixed Local Minutes Million"), ''), ',', '')) AS FIXED_LOCAL_MIN_M,
               TO_DOUBLE(REPLACE(NULLIF(TRIM("Fixed Broadband Consumption Million Gb"), ''), ',', '')) AS FIXED_BROADBAND_GB_M,
               TO_DOUBLE(REPLACE(NULLIF(TRIM("Mobile Broadband Consumption Million Gb"), ''), ',', '')) AS MOBILE_BROADBAND_GB_M,
               TO_DOUBLE(REPLACE(NULLIF(TRIM("International Internet Capacity Mbps"), ''), ',', '')) AS INTERNET_CAPACITY_MBPS
        FROM TELECOM_DB.RAW.TRA_TRAFFIC_SOURCE
    ) AS s ON t.YEAR = s.YEAR AND t.QUARTER = s.QUARTER
    WHEN NOT MATCHED THEN INSERT (
        YEAR, QUARTER, OUTGOING_INT_MIN_M,
        INCOMING_INT_MIN_M, MOBILE_LOCAL_MIN_M, FIXED_LOCAL_MIN_M,
        FIXED_BROADBAND_GB_M, MOBILE_BROADBAND_GB_M, INTERNET_CAPACITY_MBPS
    ) VALUES (
        s.YEAR, s.QUARTER, s.OUTGOING_INT_MIN_M,
        s.INCOMING_INT_MIN_M, s.MOBILE_LOCAL_MIN_M, s.FIXED_LOCAL_MIN_M,
        s.FIXED_BROADBAND_GB_M, s.MOBILE_BROADBAND_GB_M, s.INTERNET_CAPACITY_MBPS
    );
    inserted_count := SQLROWCOUNT; -- Capture before a SELECT resets DML status.

    -- Every source key/value must match the target, including NULL states.
    -- A change to an existing period conflicts and rolls back all inserts.
    WITH source_values AS (
        SELECT TO_NUMBER(REPLACE(TRIM("Year"), ',', ''), 38, 0) AS YEAR,
               TO_NUMBER(REPLACE(TRIM("Quarter"), ',', ''), 38, 0) AS QUARTER,
               TO_DOUBLE(REPLACE(NULLIF(TRIM("Outgoing International Minutes Million"), ''), ',', '')) AS OUTGOING_INT_MIN_M,
               TO_DOUBLE(REPLACE(NULLIF(TRIM("Incoming International Minutes Million"), ''), ',', '')) AS INCOMING_INT_MIN_M,
               TO_DOUBLE(REPLACE(NULLIF(TRIM("Mobile Local Minutes Million"), ''), ',', '')) AS MOBILE_LOCAL_MIN_M,
               TO_DOUBLE(REPLACE(NULLIF(TRIM("Fixed Local Minutes Million"), ''), ',', '')) AS FIXED_LOCAL_MIN_M,
               TO_DOUBLE(REPLACE(NULLIF(TRIM("Fixed Broadband Consumption Million Gb"), ''), ',', '')) AS FIXED_BROADBAND_GB_M,
               TO_DOUBLE(REPLACE(NULLIF(TRIM("Mobile Broadband Consumption Million Gb"), ''), ',', '')) AS MOBILE_BROADBAND_GB_M,
               TO_DOUBLE(REPLACE(NULLIF(TRIM("International Internet Capacity Mbps"), ''), ',', '')) AS INTERNET_CAPACITY_MBPS
        FROM TELECOM_DB.RAW.TRA_TRAFFIC_SOURCE
    )
    SELECT COUNT(*) INTO :invalid_count FROM source_values AS s
    LEFT JOIN TELECOM_DB.STAGING.TRA_TRAFFIC_CLEAN AS t
      ON t.YEAR = s.YEAR AND t.QUARTER = s.QUARTER
    WHERE t.YEAR IS NULL
       OR t.OUTGOING_INT_MIN_M IS DISTINCT FROM s.OUTGOING_INT_MIN_M
       OR t.INCOMING_INT_MIN_M IS DISTINCT FROM s.INCOMING_INT_MIN_M
       OR t.MOBILE_LOCAL_MIN_M IS DISTINCT FROM s.MOBILE_LOCAL_MIN_M
       OR t.FIXED_LOCAL_MIN_M IS DISTINCT FROM s.FIXED_LOCAL_MIN_M
       OR t.FIXED_BROADBAND_GB_M IS DISTINCT FROM s.FIXED_BROADBAND_GB_M
       OR t.MOBILE_BROADBAND_GB_M IS DISTINCT FROM s.MOBILE_BROADBAND_GB_M
       OR t.INTERNET_CAPACITY_MBPS IS DISTINCT FROM s.INTERNET_CAPACITY_MBPS;
    SELECT COUNT(*) INTO :after_count FROM TELECOM_DB.STAGING.TRA_TRAFFIC_CLEAN;
    IF (invalid_count <> 0 OR inserted_count IS NULL
        OR after_count <> before_count + inserted_count) THEN
        RAISE reconciliation_failed;
    END IF;
    SELECT COUNT(*) INTO :invalid_count FROM (
        SELECT YEAR, QUARTER FROM TELECOM_DB.STAGING.TRA_TRAFFIC_CLEAN
        GROUP BY YEAR, QUARTER HAVING COUNT(*) > 1
    );
    IF (invalid_count <> 0) THEN
        RAISE reconciliation_failed;
    END IF;

    result := OBJECT_CONSTRUCT('status', 'SUCCEEDED', 'source_rows', source_rows,
              'source_null_metrics', source_nulls, 'inserted_rows', inserted_count,
              'verified_source_rows', source_rows, 'target_rows', after_count);
    COMMIT;
    transaction_started := FALSE;
    RETURN result;
EXCEPTION
    WHEN OTHER THEN
        IF (transaction_started) THEN
            BEGIN
                ROLLBACK;
            EXCEPTION
                WHEN OTHER THEN NULL; -- Preserve the original failure.
            END;
        END IF;
        RAISE;
END;
$$;
