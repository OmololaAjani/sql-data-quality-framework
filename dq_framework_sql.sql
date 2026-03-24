-- ============================================================================
-- SQL DATA QUALITY FRAMEWORK — CUSTOMER DATASET
-- ============================================================================
-- Author  : Data Quality Framework Project
-- Version : 1.0
-- Date    : 2026-03-24
-- Purpose : Detect duplicates, null values, and format inconsistencies
--           across a 10,000+ row customer dataset.
--           Designed for SQLite; minor syntax adjustments for PostgreSQL/MySQL.
-- ============================================================================

-- ────────────────────────────────────────────────────────────────────────────
-- SECTION 0 — DATASET OVERVIEW
-- ────────────────────────────────────────────────────────────────────────────

SELECT
    COUNT(*)                                              AS total_rows,
    COUNT(DISTINCT customer_id)                           AS unique_customers,
    COUNT(DISTINCT country_code)                          AS unique_countries,
    MIN(registration_date)                                AS earliest_registration,
    MAX(registration_date)                                AS latest_registration,
    ROUND(AVG(lifetime_value), 2)                         AS avg_lifetime_value,
    SUM(CASE WHEN marketing_opt_in = 1 THEN 1 ELSE 0 END) AS opted_in_count
FROM customers;


-- ────────────────────────────────────────────────────────────────────────────
-- SECTION 1 — NULL / MISSING VALUE ANALYSIS
-- ────────────────────────────────────────────────────────────────────────────
-- Counts nulls per column and calculates percentage of total rows.
-- GDPR-sensitive fields are annotated in comments.

SELECT 'email'          AS column_name,
       SUM(CASE WHEN email IS NULL OR email = '' OR email = 'nan' THEN 1 ELSE 0 END)          AS null_count,
       ROUND(100.0 * SUM(CASE WHEN email IS NULL OR email = '' OR email = 'nan' THEN 1 ELSE 0 END) / COUNT(*), 2) AS null_pct,
       'GDPR: Direct Identifier'                          AS gdpr_note
FROM customers
UNION ALL
SELECT 'phone',
       SUM(CASE WHEN phone IS NULL OR phone = '' OR phone = 'nan' THEN 1 ELSE 0 END),
       ROUND(100.0 * SUM(CASE WHEN phone IS NULL OR phone = '' OR phone = 'nan' THEN 1 ELSE 0 END) / COUNT(*), 2),
       'GDPR: Direct Identifier'
FROM customers
UNION ALL
SELECT 'date_of_birth',
       SUM(CASE WHEN date_of_birth IS NULL OR date_of_birth = '' OR date_of_birth = 'nan' THEN 1 ELSE 0 END),
       ROUND(100.0 * SUM(CASE WHEN date_of_birth IS NULL OR date_of_birth = '' OR date_of_birth = 'nan' THEN 1 ELSE 0 END) / COUNT(*), 2),
       'GDPR: Quasi-Identifier'
FROM customers
UNION ALL
SELECT 'national_id',
       SUM(CASE WHEN national_id IS NULL OR national_id = '' OR national_id = 'nan' THEN 1 ELSE 0 END),
       ROUND(100.0 * SUM(CASE WHEN national_id IS NULL OR national_id = '' OR national_id = 'nan' THEN 1 ELSE 0 END) / COUNT(*), 2),
       'GDPR: Special Category — Government ID'
FROM customers
UNION ALL
SELECT 'country_code',
       SUM(CASE WHEN country_code IS NULL OR country_code = '' OR country_code = 'nan' THEN 1 ELSE 0 END),
       ROUND(100.0 * SUM(CASE WHEN country_code IS NULL OR country_code = '' OR country_code = 'nan' THEN 1 ELSE 0 END) / COUNT(*), 2),
       'Reference data'
FROM customers
UNION ALL
SELECT 'postal_code',
       SUM(CASE WHEN postal_code IS NULL OR postal_code = '' OR postal_code = 'nan' THEN 1 ELSE 0 END),
       ROUND(100.0 * SUM(CASE WHEN postal_code IS NULL OR postal_code = '' OR postal_code = 'nan' THEN 1 ELSE 0 END) / COUNT(*), 2),
       'GDPR: Quasi-Identifier'
FROM customers
UNION ALL
SELECT 'city',
       SUM(CASE WHEN city IS NULL OR city = '' OR city = 'nan' THEN 1 ELSE 0 END),
       ROUND(100.0 * SUM(CASE WHEN city IS NULL OR city = '' OR city = 'nan' THEN 1 ELSE 0 END) / COUNT(*), 2),
       'Reference data'
FROM customers
UNION ALL
SELECT 'gender',
       SUM(CASE WHEN gender IS NULL OR gender = '' OR gender = 'nan' THEN 1 ELSE 0 END),
       ROUND(100.0 * SUM(CASE WHEN gender IS NULL OR gender = '' OR gender = 'nan' THEN 1 ELSE 0 END) / COUNT(*), 2),
       'Sensitive attribute'
FROM customers
UNION ALL
SELECT 'subscription_tier',
       SUM(CASE WHEN subscription_tier IS NULL OR subscription_tier = '' OR subscription_tier = 'nan' THEN 1 ELSE 0 END),
       ROUND(100.0 * SUM(CASE WHEN subscription_tier IS NULL OR subscription_tier = '' OR subscription_tier = 'nan' THEN 1 ELSE 0 END) / COUNT(*), 2),
       'Business attribute'
FROM customers
UNION ALL
SELECT 'last_login_date',
       SUM(CASE WHEN last_login_date IS NULL OR last_login_date = '' OR last_login_date = 'nan' THEN 1 ELSE 0 END),
       ROUND(100.0 * SUM(CASE WHEN last_login_date IS NULL OR last_login_date = '' OR last_login_date = 'nan' THEN 1 ELSE 0 END) / COUNT(*), 2),
       'Activity timestamp'
FROM customers
ORDER BY null_count DESC;


-- ────────────────────────────────────────────────────────────────────────────
-- SECTION 2 — EXACT DUPLICATE DETECTION
-- ────────────────────────────────────────────────────────────────────────────
-- Identifies records sharing the same customer_id (should be unique).

SELECT
    customer_id,
    first_name,
    last_name,
    email,
    COUNT(*)                 AS occurrence_count,
    MIN(registration_date)   AS earliest_registration,
    MAX(registration_date)   AS latest_registration
FROM customers
GROUP BY customer_id, first_name, last_name, email
HAVING COUNT(*) > 1
ORDER BY occurrence_count DESC;

-- Count of surplus rows to be removed:
SELECT
    COUNT(*) - COUNT(DISTINCT customer_id) AS surplus_duplicate_rows
FROM customers;


-- ────────────────────────────────────────────────────────────────────────────
-- SECTION 3 — NEAR-DUPLICATE DETECTION
-- ────────────────────────────────────────────────────────────────────────────
-- Detects records with same name + email but different customer_id.
-- Indicates re-registration or data entry duplication.

SELECT
    LOWER(TRIM(first_name))       AS normalised_first,
    LOWER(TRIM(last_name))        AS normalised_last,
    LOWER(TRIM(email))            AS normalised_email,
    COUNT(DISTINCT customer_id)   AS distinct_id_count,
    GROUP_CONCAT(customer_id, ' | ') AS all_customer_ids,
    MIN(registration_date)        AS earliest_registration
FROM customers
WHERE email IS NOT NULL
  AND email NOT IN ('', 'nan')
GROUP BY
    LOWER(TRIM(first_name)),
    LOWER(TRIM(last_name)),
    LOWER(TRIM(email))
HAVING COUNT(DISTINCT customer_id) > 1
ORDER BY distinct_id_count DESC;


-- ────────────────────────────────────────────────────────────────────────────
-- SECTION 4 — EMAIL FORMAT VALIDATION
-- ────────────────────────────────────────────────────────────────────────────
-- SQLite lacks native regex; classify issues using LIKE patterns.
-- For PostgreSQL use: email ~ '^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'

SELECT
    customer_id,
    email,
    CASE
        WHEN email IS NULL OR email = '' OR email = 'nan'
            THEN 'NULL/Empty'
        WHEN email NOT LIKE '%@%'
            THEN 'Missing @ symbol'
        WHEN LENGTH(email) - LENGTH(REPLACE(email, '@', '')) > 1
            THEN 'Multiple @ symbols'
        WHEN email LIKE '%@'
            THEN 'Missing domain'
        WHEN email NOT LIKE '%.%'
            THEN 'Missing TLD'
        WHEN email LIKE '% %'
            THEN 'Contains spaces'
        ELSE 'Potentially valid'
    END AS email_issue
FROM customers
WHERE
    email IS NULL OR email = '' OR email = 'nan'
    OR email NOT LIKE '%@%'
    OR LENGTH(email) - LENGTH(REPLACE(email, '@', '')) > 1
    OR email LIKE '%@'
    OR email NOT LIKE '%.%'
    OR email LIKE '% %'
ORDER BY email_issue;

-- Summary count by issue type:
SELECT
    CASE
        WHEN email IS NULL OR email = '' OR email = 'nan' THEN 'NULL/Empty'
        WHEN email NOT LIKE '%@%'                         THEN 'Missing @ symbol'
        WHEN LENGTH(email) - LENGTH(REPLACE(email,'@','')) > 1 THEN 'Multiple @ symbols'
        WHEN email LIKE '%@'                              THEN 'Missing domain'
        WHEN email NOT LIKE '%.%'                        THEN 'Missing TLD'
        WHEN email LIKE '% %'                            THEN 'Contains spaces'
        ELSE 'Valid'
    END AS email_status,
    COUNT(*) AS count,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM customers), 2) AS pct_of_total
FROM customers
GROUP BY email_status
ORDER BY count DESC;


-- ────────────────────────────────────────────────────────────────────────────
-- SECTION 5 — PHONE FORMAT VALIDATION
-- ────────────────────────────────────────────────────────────────────────────
-- Validates against E.164 standard (+[country_code][number], 8–15 digits total).

SELECT
    customer_id,
    phone,
    CASE
        WHEN phone IS NULL OR phone = '' OR phone = 'nan'
            THEN 'NULL/Empty'
        WHEN phone LIKE '+%'
          AND LENGTH(REPLACE(REPLACE(REPLACE(phone,'+',''),'-',''),' ','')) BETWEEN 8 AND 15
          AND REPLACE(REPLACE(REPLACE(phone,'+',''),'-',''),' ','') = CAST(
              CAST(REPLACE(REPLACE(REPLACE(phone,'+',''),'-',''),' ','') AS INTEGER) AS TEXT)
            THEN 'Valid (E.164)'
        WHEN phone LIKE '___-___-____' OR phone LIKE '___-___-_____'
            THEN 'Non-standard (dashes)'
        WHEN phone LIKE '(___) ___-____'
            THEN 'Non-standard (parentheses)'
        WHEN phone LIKE '___ ___ ____'
            THEN 'Non-standard (spaces)'
        WHEN phone LIKE '%ext%' OR phone LIKE '%EXT%'
            THEN 'Contains extension'
        WHEN LENGTH(REPLACE(REPLACE(phone,'+',''),'-','')) < 7
            THEN 'Too short'
        ELSE 'Invalid format (other)'
    END AS phone_status
FROM customers
WHERE phone IS NULL OR phone = '' OR phone = 'nan'
   OR phone NOT LIKE '+%'
ORDER BY phone_status;


-- ────────────────────────────────────────────────────────────────────────────
-- SECTION 6 — DATE FORMAT & LOGIC VALIDATION
-- ────────────────────────────────────────────────────────────────────────────

-- 6a. Non-ISO date formats in date_of_birth:
SELECT
    customer_id,
    date_of_birth,
    CASE
        WHEN date_of_birth LIKE '____-__-__'  THEN 'ISO (YYYY-MM-DD)'
        WHEN date_of_birth LIKE '__/__/____'  THEN 'Non-standard (MM/DD/YYYY or DD/MM/YYYY)'
        WHEN date_of_birth LIKE '____/__/__'  THEN 'Non-standard (YYYY/MM/DD)'
        WHEN LENGTH(date_of_birth) = 8
         AND CAST(date_of_birth AS INTEGER) > 0 THEN 'Non-standard (YYYYMMDD)'
        ELSE 'Unrecognised format'
    END AS detected_format
FROM customers
WHERE date_of_birth IS NOT NULL
  AND date_of_birth NOT LIKE '____-__-__'
  AND date_of_birth NOT IN ('', 'nan');

-- 6b. Future registration dates (data integrity violation):
SELECT
    customer_id,
    first_name,
    last_name,
    registration_date,
    'Future registration date' AS issue
FROM customers
WHERE registration_date > DATE('now')
  AND registration_date IS NOT NULL;

-- 6c. Impossible ages (DOB outside plausible range):
SELECT
    customer_id,
    date_of_birth,
    ROUND((JULIANDAY('now') - JULIANDAY(date_of_birth)) / 365.25, 1) AS calculated_age,
    CASE
        WHEN (JULIANDAY('now') - JULIANDAY(date_of_birth)) / 365.25 < 0   THEN 'Future DOB'
        WHEN (JULIANDAY('now') - JULIANDAY(date_of_birth)) / 365.25 > 130 THEN 'Age > 130 years'
        WHEN (JULIANDAY('now') - JULIANDAY(date_of_birth)) / 365.25 < 18  THEN 'Underage (< 18)'
    END AS age_issue
FROM customers
WHERE date_of_birth LIKE '____-__-__'
  AND (
    (JULIANDAY('now') - JULIANDAY(date_of_birth)) / 365.25 < 0
    OR (JULIANDAY('now') - JULIANDAY(date_of_birth)) / 365.25 > 130
    OR (JULIANDAY('now') - JULIANDAY(date_of_birth)) / 365.25 < 18
  );


-- ────────────────────────────────────────────────────────────────────────────
-- SECTION 7 — COUNTRY CODE REFERENCE VALIDATION
-- ────────────────────────────────────────────────────────────────────────────

SELECT
    customer_id,
    country_code,
    country_name,
    'Invalid ISO 3166-1 alpha-2 code' AS issue
FROM customers
WHERE country_code NOT IN (
    'US','GB','DE','FR','CA','AU','NL','SE','NO','DK','IT','ES','PL','BR','IN'
)
ORDER BY country_code;

-- Frequency of invalid codes:
SELECT
    country_code,
    COUNT(*) AS occurrence_count
FROM customers
WHERE country_code NOT IN (
    'US','GB','DE','FR','CA','AU','NL','SE','NO','DK','IT','ES','PL','BR','IN'
)
GROUP BY country_code
ORDER BY occurrence_count DESC;


-- ────────────────────────────────────────────────────────────────────────────
-- SECTION 8 — NUMERIC RANGE & BUSINESS RULE VALIDATION
-- ────────────────────────────────────────────────────────────────────────────

SELECT
    customer_id,
    lifetime_value,
    num_orders,
    CASE
        WHEN lifetime_value < 0      THEN 'Negative lifetime_value'
        WHEN num_orders < 0          THEN 'Negative num_orders'
        WHEN lifetime_value > 50000  THEN 'Outlier: lifetime_value > 50,000'
        WHEN num_orders > 500        THEN 'Outlier: num_orders > 500'
    END AS business_rule_violation
FROM customers
WHERE lifetime_value < 0
   OR num_orders < 0
   OR lifetime_value > 50000
   OR num_orders > 500
ORDER BY business_rule_violation;


-- ────────────────────────────────────────────────────────────────────────────
-- SECTION 9 — WHITESPACE & CASE ANOMALY DETECTION
-- ────────────────────────────────────────────────────────────────────────────

SELECT
    customer_id,
    first_name,
    last_name,
    CASE
        WHEN first_name != TRIM(first_name) THEN 'Leading/trailing whitespace in first_name'
        WHEN last_name  != TRIM(last_name)  THEN 'Leading/trailing whitespace in last_name'
        WHEN first_name = UPPER(first_name) AND LENGTH(first_name) > 1 THEN 'ALL-CAPS first_name'
        WHEN last_name  = UPPER(last_name)  AND LENGTH(last_name)  > 1 THEN 'ALL-CAPS last_name'
    END AS anomaly_type
FROM customers
WHERE first_name != TRIM(first_name)
   OR last_name  != TRIM(last_name)
   OR (first_name = UPPER(first_name) AND LENGTH(first_name) > 1)
   OR (last_name  = UPPER(last_name)  AND LENGTH(last_name)  > 1);


-- ────────────────────────────────────────────────────────────────────────────
-- SECTION 10 — MASTER DQ SCORECARD (SINGLE-QUERY SUMMARY)
-- ────────────────────────────────────────────────────────────────────────────

SELECT
    COUNT(*)                                                                   AS total_rows,
    -- Duplicates
    COUNT(*) - COUNT(DISTINCT customer_id)                                     AS exact_duplicate_rows,
    -- Nulls (key fields)
    SUM(CASE WHEN email IS NULL OR email IN ('','nan') THEN 1 ELSE 0 END)      AS null_email,
    SUM(CASE WHEN phone IS NULL OR phone IN ('','nan') THEN 1 ELSE 0 END)      AS null_phone,
    SUM(CASE WHEN national_id IS NULL OR national_id IN ('','nan') THEN 1 ELSE 0 END) AS null_national_id,
    SUM(CASE WHEN date_of_birth IS NULL OR date_of_birth IN ('','nan') THEN 1 ELSE 0 END) AS null_dob,
    -- Format issues
    SUM(CASE WHEN email NOT LIKE '%@%.%' AND email IS NOT NULL AND email NOT IN ('','nan') THEN 1 ELSE 0 END) AS invalid_email_fmt,
    SUM(CASE WHEN phone NOT LIKE '+%'   AND phone IS NOT NULL AND phone NOT IN ('','nan') THEN 1 ELSE 0 END) AS non_e164_phone,
    SUM(CASE WHEN date_of_birth NOT LIKE '____-__-__' AND date_of_birth IS NOT NULL AND date_of_birth NOT IN ('','nan') THEN 1 ELSE 0 END) AS non_iso_dob,
    -- Reference data
    SUM(CASE WHEN country_code NOT IN ('US','GB','DE','FR','CA','AU','NL','SE','NO','DK','IT','ES','PL','BR','IN') THEN 1 ELSE 0 END) AS invalid_country_code,
    -- Business rules
    SUM(CASE WHEN lifetime_value < 0 THEN 1 ELSE 0 END)                       AS negative_ltv,
    SUM(CASE WHEN num_orders < 0 THEN 1 ELSE 0 END)                           AS negative_orders,
    SUM(CASE WHEN registration_date > DATE('now') THEN 1 ELSE 0 END)          AS future_reg_dates,
    -- Whitespace
    SUM(CASE WHEN first_name != TRIM(first_name) OR last_name != TRIM(last_name) THEN 1 ELSE 0 END) AS whitespace_anomalies
FROM customers;


-- ────────────────────────────────────────────────────────────────────────────
-- SECTION 11 — REMEDIATION SCRIPTS
-- ────────────────────────────────────────────────────────────────────────────

-- 11a. Remove exact duplicates (keep earliest rowid):
-- DELETE FROM customers
-- WHERE rowid NOT IN (
--     SELECT MIN(rowid) FROM customers GROUP BY customer_id
-- );

-- 11b. Normalise email (trim + lowercase):
-- UPDATE customers
-- SET email = LOWER(TRIM(email))
-- WHERE email IS NOT NULL;

-- 11c. Normalise phone (remove dashes and spaces):
-- UPDATE customers
-- SET phone = REPLACE(REPLACE(REPLACE(phone, '-', ''), ' ', ''), '(', '')
-- WHERE phone IS NOT NULL;

-- 11d. Fix negative lifetime_value:
-- UPDATE customers
-- SET lifetime_value = ABS(lifetime_value)
-- WHERE lifetime_value < 0;

-- 11e. Fix negative num_orders:
-- UPDATE customers
-- SET num_orders = 0
-- WHERE num_orders < 0;

-- 11f. Nullify future registration dates:
-- UPDATE customers
-- SET registration_date = NULL
-- WHERE registration_date > DATE('now');

-- 11g. Trim whitespace from name fields:
-- UPDATE customers
-- SET first_name = TRIM(first_name),
--     last_name  = TRIM(last_name);

-- 11h. Default invalid country codes to 'XX':
-- UPDATE customers
-- SET country_code = 'XX'
-- WHERE country_code NOT IN (
--     'US','GB','DE','FR','CA','AU','NL','SE','NO','DK','IT','ES','PL','BR','IN'
-- );

-- 11i. Add preventive constraints (run after cleanse):
-- CREATE UNIQUE INDEX IF NOT EXISTS idx_unique_customer_id ON customers(customer_id);
-- -- Note: SQLite CHECK constraints must be added at table creation time.
-- -- For PostgreSQL/MySQL:
-- -- ALTER TABLE customers ADD CONSTRAINT chk_ltv_positive CHECK (lifetime_value >= 0);
-- -- ALTER TABLE customers ADD CONSTRAINT chk_orders_positive CHECK (num_orders >= 0);
-- -- ALTER TABLE customers ADD CONSTRAINT chk_email_format CHECK (email ~ '^[^@]+@[^@]+\.[^@]+$');

-- ============================================================================
-- END OF DQ FRAMEWORK SQL SCRIPT
-- ============================================================================
