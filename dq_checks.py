"""
SQL-Based Data Quality Framework
=================================
Executes 8 categories of DQ checks against the customers SQLite database
and collects all results into structured DataFrames for the audit report.

Check Categories:
  1. NULL / Missing Value Analysis
  2. Exact Duplicate Detection
  3. Near-Duplicate Detection (same name + email, different ID)
  4. Email Format Validation
  5. Phone Format Validation
  6. Date Format & Logic Validation
  7. Domain / Reference Data Validation (country codes)
  8. Numeric Range & Business Rule Validation
  9. Whitespace / Case Anomaly Detection
 10. GDPR Risk Field Inventory
"""

import sqlite3
import pandas as pd
import re
import json
from datetime import datetime

DB_PATH = "/home/ubuntu/dq_framework/customers.db"
conn = sqlite3.connect(DB_PATH)

# ── Utility ───────────────────────────────────────────────────────────────────

def sql(query, params=None):
    if params:
        return pd.read_sql_query(query, conn, params=params)
    return pd.read_sql_query(query, conn)

def pct(n, total):
    return round(100 * n / total, 2) if total else 0

TOTAL_ROWS = sql("SELECT COUNT(*) AS n FROM customers").iloc[0]["n"]
print(f"Total rows in customers table: {TOTAL_ROWS}")

# Valid ISO-3166-1 alpha-2 codes (subset used in dataset)
VALID_COUNTRY_CODES = {
    "US","GB","DE","FR","CA","AU","NL","SE","NO","DK","IT","ES","PL","BR","IN"
}

# GDPR-sensitive fields
GDPR_FIELDS = {
    "email"        : "Direct identifier – unique personal contact",
    "phone"        : "Direct identifier – unique personal contact",
    "date_of_birth": "Quasi-identifier – can re-identify when combined",
    "national_id"  : "Special category – government-issued identifier",
    "ip_address"   : "Online identifier per GDPR Art. 4(1)",
    "first_name"   : "Quasi-identifier – partial personal identifier",
    "last_name"    : "Quasi-identifier – partial personal identifier",
    "postal_code"  : "Quasi-identifier – geographic locator",
}

results = {}   # will hold all check result DataFrames

# ═══════════════════════════════════════════════════════════════════════════════
# CHECK 1 — NULL / MISSING VALUE ANALYSIS
# ═══════════════════════════════════════════════════════════════════════════════
print("\n── CHECK 1: NULL / Missing Values ──")

null_rows = []
columns = sql("PRAGMA table_info(customers)")["name"].tolist()

for col in columns:
    q = f'SELECT COUNT(*) AS null_count FROM customers WHERE "{col}" IS NULL OR CAST("{col}" AS TEXT) = "" OR CAST("{col}" AS TEXT) = "nan"'
    n = sql(q).iloc[0]["null_count"]
    is_gdpr = col in GDPR_FIELDS
    severity = "HIGH" if (is_gdpr and n > 0) else ("MEDIUM" if n > 0 else "LOW")
    null_rows.append({
        "column"         : col,
        "null_count"     : n,
        "null_pct"       : pct(n, TOTAL_ROWS),
        "gdpr_sensitive" : is_gdpr,
        "severity"       : severity,
        "remediation"    : (
            "Impute with domain default or flag for manual review; "
            "enforce NOT NULL constraint post-cleanse"
            if n > 0 else "No action required"
        )
    })

df_nulls = pd.DataFrame(null_rows)
results["null_analysis"] = df_nulls
print(df_nulls[df_nulls["null_count"] > 0][["column","null_count","null_pct","severity"]].to_string())

# ═══════════════════════════════════════════════════════════════════════════════
# CHECK 2 — EXACT DUPLICATE DETECTION
# ═══════════════════════════════════════════════════════════════════════════════
print("\n── CHECK 2: Exact Duplicates ──")

exact_dup_sql = """
SELECT
    customer_id, first_name, last_name, email, phone,
    date_of_birth, country_code,
    COUNT(*) AS occurrence_count
FROM customers
GROUP BY customer_id, first_name, last_name, email, phone, date_of_birth, country_code
HAVING COUNT(*) > 1
ORDER BY occurrence_count DESC
"""
df_exact_dups = sql(exact_dup_sql)
df_exact_dups["issue_type"]   = "Exact Duplicate"
df_exact_dups["severity"]     = "HIGH"
df_exact_dups["gdpr_risk"]    = True
df_exact_dups["remediation"]  = "Retain record with earliest registration_date; DELETE surplus rows; add UNIQUE constraint on customer_id"
results["exact_duplicates"] = df_exact_dups

total_exact_dup_rows = int(df_exact_dups["occurrence_count"].sum()) - len(df_exact_dups)
print(f"  Duplicate groups: {len(df_exact_dups)}  |  Surplus rows: {total_exact_dup_rows}")

# ═══════════════════════════════════════════════════════════════════════════════
# CHECK 3 — NEAR-DUPLICATE DETECTION
# ═══════════════════════════════════════════════════════════════════════════════
print("\n── CHECK 3: Near-Duplicates (same name+email, different ID) ──")

near_dup_sql = """
SELECT
    LOWER(TRIM(first_name)) AS norm_first,
    LOWER(TRIM(last_name))  AS norm_last,
    LOWER(TRIM(email))      AS norm_email,
    COUNT(DISTINCT customer_id) AS id_count,
    GROUP_CONCAT(customer_id, ' | ') AS customer_ids,
    MIN(registration_date) AS earliest_reg
FROM customers
WHERE email IS NOT NULL AND email != '' AND email != 'nan'
GROUP BY norm_first, norm_last, norm_email
HAVING COUNT(DISTINCT customer_id) > 1
ORDER BY id_count DESC
"""
df_near_dups = sql(near_dup_sql)
df_near_dups["issue_type"]  = "Near-Duplicate"
df_near_dups["severity"]    = "HIGH"
df_near_dups["gdpr_risk"]   = True
df_near_dups["remediation"] = "Merge records using Master Data Management (MDM) rules; keep earliest registration; consolidate order history"
results["near_duplicates"] = df_near_dups
print(f"  Near-duplicate groups: {len(df_near_dups)}")

# ═══════════════════════════════════════════════════════════════════════════════
# CHECK 4 — EMAIL FORMAT VALIDATION
# ═══════════════════════════════════════════════════════════════════════════════
print("\n── CHECK 4: Email Format Validation ──")

# Pull all non-null emails
df_emails = sql("SELECT customer_id, email FROM customers WHERE email IS NOT NULL AND email != '' AND email != 'nan'")

EMAIL_REGEX = re.compile(r'^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$')

def classify_email_issue(e):
    if pd.isna(e) or str(e).strip() == "":
        return "NULL/Empty"
    e = str(e).strip()
    if "@" not in e:
        return "Missing @ symbol"
    if e.count("@") > 1:
        return "Multiple @ symbols"
    local, _, domain = e.partition("@")
    if not domain:
        return "Missing domain"
    if "." not in domain:
        return "Missing TLD"
    if " " in e:
        return "Contains spaces"
    if not EMAIL_REGEX.match(e):
        return "Invalid format (other)"
    return "Valid"

df_emails["email_status"] = df_emails["email"].apply(classify_email_issue)
email_summary = df_emails["email_status"].value_counts().reset_index()
email_summary.columns = ["email_issue","count"]
email_summary["pct_of_non_null"] = email_summary["count"].apply(lambda x: pct(x, len(df_emails)))
email_summary["gdpr_sensitive"]  = True
email_summary["severity"]        = email_summary["email_issue"].apply(
    lambda x: "LOW" if x == "Valid" else "HIGH"
)
email_summary["remediation"] = email_summary["email_issue"].apply(lambda x: {
    "Missing @ symbol"      : "Flag for manual correction; regex-enforce on ingestion",
    "Multiple @ symbols"    : "Strip extra @ via REPLACE(); re-validate",
    "Missing domain"        : "Flag as undeliverable; request re-submission",
    "Missing TLD"           : "Attempt domain lookup; flag if unresolvable",
    "Contains spaces"       : "TRIM() and REPLACE(' ','') then re-validate",
    "Invalid format (other)": "Quarantine to staging; manual review required",
    "Valid"                 : "No action required",
}.get(x, "Review manually"))

results["email_validation"] = email_summary
results["email_flagged_rows"] = df_emails[df_emails["email_status"] != "Valid"]
print(email_summary.to_string())

# ═══════════════════════════════════════════════════════════════════════════════
# CHECK 5 — PHONE FORMAT VALIDATION
# ═══════════════════════════════════════════════════════════════════════════════
print("\n── CHECK 5: Phone Format Validation ──")

df_phones = sql("SELECT customer_id, phone FROM customers WHERE phone IS NOT NULL AND phone != '' AND phone != 'nan'")

E164_REGEX   = re.compile(r'^\+[1-9]\d{7,14}$')
DASHES_REGEX = re.compile(r'^\d{3}-\d{3}-\d{4,}$')
PARENS_REGEX = re.compile(r'^\(\d{3}\)\s?\d{3}-\d{4,}$')
SPACES_REGEX = re.compile(r'^\d{3}\s\d{3}\s\d{4,}$')

def classify_phone(p):
    if pd.isna(p) or str(p).strip() == "":
        return "NULL/Empty"
    p = str(p).strip()
    if E164_REGEX.match(p):
        return "Valid (E.164)"
    if DASHES_REGEX.match(p):
        return "Non-standard (dashes)"
    if PARENS_REGEX.match(p):
        return "Non-standard (parentheses)"
    if SPACES_REGEX.match(p):
        return "Non-standard (spaces)"
    if p.isdigit() and len(p) >= 7:
        return "Non-standard (digits only)"
    if "ext." in p.lower():
        return "Contains extension"
    if len(p.replace("+","").replace("-","").replace(" ","")) < 7:
        return "Too short"
    return "Invalid format (other)"

df_phones["phone_status"] = df_phones["phone"].apply(classify_phone)
phone_summary = df_phones["phone_status"].value_counts().reset_index()
phone_summary.columns = ["phone_issue","count"]
phone_summary["pct_of_non_null"] = phone_summary["count"].apply(lambda x: pct(x, len(df_phones)))
phone_summary["gdpr_sensitive"]  = True
phone_summary["severity"]        = phone_summary["phone_issue"].apply(
    lambda x: "LOW" if "Valid" in x else ("HIGH" if x in ["Too short","Invalid format (other)"] else "MEDIUM")
)
phone_summary["remediation"] = phone_summary["phone_issue"].apply(lambda x: {
    "Valid (E.164)"              : "No action required",
    "Non-standard (dashes)"      : "Normalise: REPLACE('-',''); prepend country code",
    "Non-standard (parentheses)" : "Strip parentheses via REGEXP_REPLACE; normalise to E.164",
    "Non-standard (spaces)"      : "REPLACE(' ',''); normalise to E.164",
    "Non-standard (digits only)" : "Prepend '+' and country code based on country_code field",
    "Contains extension"         : "Split extension into separate column; normalise base number",
    "Too short"                  : "Flag as invalid; request re-submission from customer",
    "Invalid format (other)"     : "Quarantine; manual review required",
}.get(x, "Review manually"))

results["phone_validation"] = phone_summary
results["phone_flagged_rows"] = df_phones[df_phones["phone_status"] != "Valid (E.164)"]
print(phone_summary.to_string())

# ═══════════════════════════════════════════════════════════════════════════════
# CHECK 6 — DATE FORMAT & LOGIC VALIDATION
# ═══════════════════════════════════════════════════════════════════════════════
print("\n── CHECK 6: Date Format & Logic Validation ──")

df_dates = sql("""
    SELECT customer_id, date_of_birth, registration_date, last_login_date
    FROM customers
    WHERE date_of_birth IS NOT NULL OR registration_date IS NOT NULL
""")

ISO_DATE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
US_DATE  = re.compile(r'^\d{2}/\d{2}/\d{4}$')
EU_DATE  = re.compile(r'^\d{2}/\d{2}/\d{4}$')
SL_DATE  = re.compile(r'^\d{4}/\d{2}/\d{2}$')
NS_DATE  = re.compile(r'^\d{8}$')
TX_DATE  = re.compile(r'^\d{1,2}\s[A-Za-z]{3}\s\d{4}$')
TODAY    = datetime.now()

date_issues = []

for _, row in df_dates.iterrows():
    for field in ["date_of_birth","registration_date","last_login_date"]:
        val = str(row[field]) if pd.notna(row[field]) else None
        if val is None or val in ["nan","None",""]:
            continue
        issue = None
        fmt   = None
        if ISO_DATE.match(val):
            fmt = "ISO (YYYY-MM-DD)"
            # Logic checks
            try:
                dt = datetime.strptime(val, "%Y-%m-%d")
                if field == "date_of_birth":
                    age = (TODAY - dt).days / 365.25
                    if age < 0 or age > 130:
                        issue = "Impossible DOB (age out of range)"
                    elif age < 18:
                        issue = "Underage customer (DOB < 18 years)"
                if field == "registration_date" and dt > TODAY:
                    issue = "Future registration date"
            except:
                issue = "Unparseable ISO date"
        elif US_DATE.match(val):
            fmt = "US (MM/DD/YYYY)"
            issue = "Non-standard date format"
        elif SL_DATE.match(val):
            fmt = "Slash (YYYY/MM/DD)"
            issue = "Non-standard date format"
        elif NS_DATE.match(val):
            fmt = "No-separator (YYYYMMDD)"
            issue = "Non-standard date format"
        elif TX_DATE.match(val):
            fmt = "Text month (DD Mon YYYY)"
            issue = "Non-standard date format"
        else:
            fmt = "Unknown"
            issue = "Unrecognised date format"

        if issue:
            date_issues.append({
                "customer_id"  : row["customer_id"],
                "field"        : field,
                "value"        : val,
                "detected_fmt" : fmt,
                "issue"        : issue,
                "gdpr_sensitive": field == "date_of_birth",
                "severity"     : "HIGH" if "Impossible" in (issue or "") or "Future" in (issue or "") else "MEDIUM",
                "remediation"  : {
                    "Non-standard date format"       : "Standardise to ISO 8601 (YYYY-MM-DD) via STR_TO_DATE(); update ingestion pipeline",
                    "Future registration date"       : "Set to NULL and flag for investigation; block future dates at API layer",
                    "Impossible DOB (age out of range)": "Nullify and request re-submission; add CHECK constraint (age BETWEEN 0 AND 130)",
                    "Underage customer (DOB < 18 years)": "Flag for COPPA/GDPR-minor compliance review",
                    "Unrecognised date format"       : "Quarantine row; manual parsing required",
                }.get(issue, "Review manually")
            })

df_date_issues = pd.DataFrame(date_issues) if date_issues else pd.DataFrame(columns=[
    "customer_id","field","value","detected_fmt","issue","gdpr_sensitive","severity","remediation"
])
date_issue_summary = df_date_issues.groupby(["field","issue","severity"]).size().reset_index(name="count")
results["date_issues"]         = df_date_issues
results["date_issue_summary"]  = date_issue_summary
print(date_issue_summary.to_string())

# ═══════════════════════════════════════════════════════════════════════════════
# CHECK 7 — COUNTRY CODE REFERENCE VALIDATION
# ═══════════════════════════════════════════════════════════════════════════════
print("\n── CHECK 7: Country Code Validation ──")

df_cc = sql("SELECT customer_id, country_code, country_name FROM customers")
df_cc["cc_valid"] = df_cc["country_code"].apply(
    lambda x: x in VALID_COUNTRY_CODES if pd.notna(x) and str(x) not in ["nan",""] else False
)
invalid_cc = df_cc[~df_cc["cc_valid"]].copy()
invalid_cc["issue_type"]  = "Invalid/Unknown Country Code"
invalid_cc["severity"]    = "MEDIUM"
invalid_cc["gdpr_risk"]   = False
invalid_cc["remediation"] = "Cross-reference with country_name column; attempt lookup; default to 'XX' (unknown) if unresolvable"

cc_summary = invalid_cc["country_code"].value_counts().reset_index()
cc_summary.columns = ["country_code","invalid_count"]
results["country_code_issues"] = invalid_cc
results["country_code_summary"] = cc_summary
print(f"  Invalid country codes: {len(invalid_cc)}")
print(cc_summary.to_string())

# ═══════════════════════════════════════════════════════════════════════════════
# CHECK 8 — NUMERIC RANGE & BUSINESS RULE VALIDATION
# ═══════════════════════════════════════════════════════════════════════════════
print("\n── CHECK 8: Numeric Range & Business Rules ──")

numeric_issues_sql = """
SELECT
    customer_id,
    lifetime_value,
    num_orders,
    CASE
        WHEN lifetime_value < 0            THEN 'Negative lifetime_value'
        WHEN num_orders < 0                THEN 'Negative num_orders'
        WHEN lifetime_value > 50000        THEN 'Suspiciously high lifetime_value (>50k)'
        WHEN num_orders > 500              THEN 'Suspiciously high num_orders (>500)'
        ELSE NULL
    END AS issue
FROM customers
WHERE
    lifetime_value < 0
    OR num_orders < 0
    OR lifetime_value > 50000
    OR num_orders > 500
"""
df_numeric = sql(numeric_issues_sql)
df_numeric["severity"]    = df_numeric["issue"].apply(
    lambda x: "HIGH" if "Negative" in x else "MEDIUM"
)
df_numeric["gdpr_risk"]   = False
df_numeric["remediation"] = df_numeric["issue"].apply(lambda x: {
    "Negative lifetime_value"                 : "ABS() correction or NULL; add CHECK(lifetime_value >= 0)",
    "Negative num_orders"                     : "Set to 0; add CHECK(num_orders >= 0)",
    "Suspiciously high lifetime_value (>50k)" : "Flag for manual review; check for data entry error",
    "Suspiciously high num_orders (>500)"     : "Flag for manual review; possible bot/test account",
}.get(x, "Review"))

numeric_summary = df_numeric["issue"].value_counts().reset_index()
numeric_summary.columns = ["issue","count"]
results["numeric_issues"]         = df_numeric
results["numeric_issue_summary"]  = numeric_summary
print(numeric_summary.to_string())

# ═══════════════════════════════════════════════════════════════════════════════
# CHECK 9 — WHITESPACE / CASE ANOMALIES
# ═══════════════════════════════════════════════════════════════════════════════
print("\n── CHECK 9: Whitespace / Case Anomalies ──")

ws_sql = """
SELECT customer_id, first_name, last_name,
    CASE
        WHEN first_name != TRIM(first_name)  THEN 'Leading/trailing whitespace in first_name'
        WHEN last_name  != TRIM(last_name)   THEN 'Leading/trailing whitespace in last_name'
        WHEN first_name = UPPER(first_name) AND LENGTH(first_name) > 1 THEN 'ALL-CAPS first_name'
        WHEN last_name  = UPPER(last_name)  AND LENGTH(last_name)  > 1 THEN 'ALL-CAPS last_name'
        ELSE NULL
    END AS issue
FROM customers
WHERE
    first_name != TRIM(first_name)
    OR last_name  != TRIM(last_name)
    OR (first_name = UPPER(first_name) AND LENGTH(first_name) > 1)
    OR (last_name  = UPPER(last_name)  AND LENGTH(last_name)  > 1)
"""
df_ws = sql(ws_sql)
df_ws["severity"]    = "LOW"
df_ws["gdpr_risk"]   = True
df_ws["remediation"] = df_ws["issue"].apply(lambda x:
    "TRIM(first_name) / TRIM(last_name); apply INITCAP() for consistent casing"
    if "whitespace" in str(x).lower() else
    "INITCAP() / PROPER() to normalise casing"
)
ws_summary = df_ws["issue"].value_counts().reset_index()
ws_summary.columns = ["issue","count"]
results["whitespace_issues"]        = df_ws
results["whitespace_issue_summary"] = ws_summary
print(ws_summary.to_string())

# ═══════════════════════════════════════════════════════════════════════════════
# CHECK 10 — GDPR RISK FIELD INVENTORY
# ═══════════════════════════════════════════════════════════════════════════════
print("\n── CHECK 10: GDPR Risk Field Inventory ──")

gdpr_rows = []
for field, rationale in GDPR_FIELDS.items():
    null_count  = df_nulls[df_nulls["column"] == field]["null_count"].values
    null_count  = int(null_count[0]) if len(null_count) else 0
    null_pct_v  = pct(null_count, TOTAL_ROWS)

    # count format issues for this field
    fmt_issues = 0
    if field == "email":
        fmt_issues = int(email_summary[email_summary["email_issue"] != "Valid"]["count"].sum())
    elif field == "phone":
        fmt_issues = int(phone_summary[phone_summary["phone_issue"] != "Valid (E.164)"]["count"].sum())
    elif field == "date_of_birth":
        fmt_issues = int(df_date_issues[df_date_issues["field"] == "date_of_birth"].shape[0])

    gdpr_rows.append({
        "field"                 : field,
        "gdpr_category"         : "Direct Identifier" if field in ["email","phone","national_id"] else "Quasi-Identifier / Online ID",
        "rationale"             : rationale,
        "null_count"            : null_count,
        "null_pct"              : null_pct_v,
        "format_issues"         : fmt_issues,
        "risk_level"            : "CRITICAL" if field in ["national_id","email","phone"] else "HIGH",
        "recommended_control"   : {
            "email"        : "Encrypt at rest (AES-256); hash for analytics; mask in non-prod",
            "phone"        : "Encrypt at rest; last 4 digits only in UI; tokenise for comms",
            "date_of_birth": "Store as age-band in analytics; encrypt raw value",
            "national_id"  : "Encrypt + tokenise; restrict access to authorised roles only",
            "ip_address"   : "Anonymise last octet for analytics; full value in security logs only",
            "first_name"   : "Pseudonymise in analytics pipelines",
            "last_name"    : "Pseudonymise in analytics pipelines",
            "postal_code"  : "Generalise to region/state for analytics",
        }.get(field, "Apply standard PII controls"),
        "retention_recommendation": "Delete or anonymise after purpose fulfilled; max 3 years inactive",
    })

df_gdpr = pd.DataFrame(gdpr_rows)
results["gdpr_inventory"] = df_gdpr
print(df_gdpr[["field","gdpr_category","risk_level","null_count","format_issues"]].to_string())

# ═══════════════════════════════════════════════════════════════════════════════
# MASTER ISSUE SUMMARY
# ═══════════════════════════════════════════════════════════════════════════════
print("\n── MASTER SUMMARY ──")

master_summary = pd.DataFrame([
    {"check_category": "NULL / Missing Values",
     "total_issues": int(df_nulls[df_nulls["null_count"] > 0]["null_count"].sum()),
     "affected_columns": int((df_nulls["null_count"] > 0).sum()),
     "highest_severity": "HIGH",
     "gdpr_risk": True},
    {"check_category": "Exact Duplicates",
     "total_issues": total_exact_dup_rows,
     "affected_columns": 1,
     "highest_severity": "HIGH",
     "gdpr_risk": True},
    {"check_category": "Near-Duplicates",
     "total_issues": int(df_near_dups["id_count"].sum()) - len(df_near_dups),
     "affected_columns": 3,
     "highest_severity": "HIGH",
     "gdpr_risk": True},
    {"check_category": "Email Format Issues",
     "total_issues": int(email_summary[email_summary["email_issue"] != "Valid"]["count"].sum()),
     "affected_columns": 1,
     "highest_severity": "HIGH",
     "gdpr_risk": True},
    {"check_category": "Phone Format Issues",
     "total_issues": int(phone_summary[phone_summary["phone_issue"] != "Valid (E.164)"]["count"].sum()),
     "affected_columns": 1,
     "highest_severity": "MEDIUM",
     "gdpr_risk": True},
    {"check_category": "Date Format / Logic Issues",
     "total_issues": len(df_date_issues),
     "affected_columns": 3,
     "highest_severity": "HIGH",
     "gdpr_risk": True},
    {"check_category": "Invalid Country Codes",
     "total_issues": len(invalid_cc),
     "affected_columns": 1,
     "highest_severity": "MEDIUM",
     "gdpr_risk": False},
    {"check_category": "Numeric Range Violations",
     "total_issues": len(df_numeric),
     "affected_columns": 2,
     "highest_severity": "HIGH",
     "gdpr_risk": False},
    {"check_category": "Whitespace / Case Anomalies",
     "total_issues": len(df_ws),
     "affected_columns": 2,
     "highest_severity": "LOW",
     "gdpr_risk": True},
])

master_summary["pct_of_total_rows"] = master_summary["total_issues"].apply(
    lambda x: pct(x, TOTAL_ROWS)
)
results["master_summary"] = master_summary
print(master_summary.to_string())

# ── Persist results ───────────────────────────────────────────────────────────
import pickle
with open("/home/ubuntu/dq_framework/dq_results.pkl", "wb") as f:
    pickle.dump(results, f)

print("\n✓ All DQ check results saved to /home/ubuntu/dq_framework/dq_results.pkl")
conn.close()
