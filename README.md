# SQL-Based Data Quality Framework — Customer Dataset Audit

> **A production-grade data quality framework** designed to detect duplicates, null values, and format inconsistencies across a 10,000+ row customer dataset, with a full Excel audit report, GDPR risk inventory, and SQL remediation scripts.

---

## Project Overview

| Attribute | Detail |
|---|---|
| **Dataset Size** | 10,046 customer records across 20 columns |
| **Total Issues Detected** | 6,986 across 9 check categories |
| **GDPR-Risk Issues** | 6,276 in PII/sensitive fields |
| **Overall DQ Score** | 68.4% (pre-remediation) |
| **Tech Stack** | Python 3.11 · SQLite · pandas · openpyxl · matplotlib |
| **Deliverables** | Excel audit report · SQL framework script · 6 visualisation charts |

---

## What This Project Demonstrates

This project showcases end-to-end data quality engineering skills applicable to any real-world customer data platform, data warehouse, or CRM system. It covers the full DQ lifecycle:

1. **Data Profiling** — systematic column-level analysis of completeness, validity, and consistency
2. **SQL-Driven Detection** — 10 check categories implemented as reusable SQL queries
3. **GDPR Compliance Awareness** — PII field inventory with risk classification per GDPR Art. 4(1)
4. **Audit Reporting** — professional Excel workbook with pivot tables, conditional formatting, and embedded charts
5. **Remediation Planning** — prioritised sprint roadmap with executable SQL fix scripts

---

## Data Quality Checks Implemented

| # | Check Category | Issues Found | Severity | GDPR Risk |
|---|---|---|---|---|
| 1 | NULL / Missing Values | 4,005 | HIGH | YES |
| 2 | Exact Duplicates | 128 | HIGH | YES |
| 3 | Near-Duplicates (name+email) | 132 | HIGH | YES |
| 4 | Email Format Validation | 401 | HIGH | YES |
| 5 | Phone Format Validation (E.164) | 579 | MEDIUM | YES |
| 6 | Date Format & Logic Issues | 438 | HIGH | YES |
| 7 | Invalid Country Codes (ISO 3166) | 591 | MEDIUM | No |
| 8 | Numeric Range Violations | 119 | HIGH | No |
| 9 | Whitespace / Case Anomalies | 593 | LOW | YES |

---

## GDPR-Flagged Fields

| Field | GDPR Category | Risk Level | Recommended Control |
|---|---|---|---|
| `email` | Direct Identifier | CRITICAL | AES-256 encryption; hash for analytics |
| `phone` | Direct Identifier | CRITICAL | Tokenise; mask last 4 digits in UI |
| `national_id` | Special Category | CRITICAL | Encrypt + tokenise; role-based access |
| `date_of_birth` | Quasi-Identifier | HIGH | Store as age-band in analytics |
| `ip_address` | Online Identifier | HIGH | Anonymise last octet for analytics |
| `first_name` | Quasi-Identifier | HIGH | Pseudonymise in analytics pipelines |
| `last_name` | Quasi-Identifier | HIGH | Pseudonymise in analytics pipelines |
| `postal_code` | Quasi-Identifier | HIGH | Generalise to region/state |

---

## Excel Audit Report Structure (12 Sheets)

| Sheet | Content |
|---|---|
| **1. Executive Dashboard** | KPI tiles, issue overview bar chart, severity pie chart |
| **2. Master Issue Summary** | Pivot-table view of all check categories, sorted by priority |
| **3. NULL Analysis** | Per-column null counts with GDPR flags and colour-scale formatting |
| **4. Duplicate Records** | Exact duplicate groups + near-duplicate clusters |
| **5. Email Validation** | Summary pivot + 300 flagged email records |
| **6. Phone Validation** | E.164 compliance summary + flagged phone records |
| **7. Date Issues** | Non-ISO formats, future dates, impossible ages |
| **8. Country Code Issues** | ISO 3166-1 validation failures |
| **9. Numeric Violations** | Negative values, outlier detection |
| **10. Whitespace & Case** | Leading/trailing spaces, ALL-CAPS anomalies |
| **11. GDPR Risk Inventory** | Full PII field register with controls and retention guidance |
| **12. Remediation Roadmap** | 13-item sprint plan with executable SQL scripts |

---

## Remediation Roadmap Summary

### Sprint 1 — Immediate (Data Integrity & GDPR Critical)
- Remove 128 exact duplicate records (`DELETE` + `UNIQUE INDEX`)
- Nullify and flag 403 missing `national_id` values for re-collection
- Nullify and flag 402 missing `email` values
- Nullify 50 future `registration_date` values
- Correct 119 negative `lifetime_value` and `num_orders` values

### Sprint 2 — Short-term (Format Standardisation)
- Normalise 401 invalid email formats (trim, lowercase, regex validation)
- Normalise 579 phone numbers to E.164 standard
- Standardise 388 non-ISO date formats to `YYYY-MM-DD`
- Merge 132 near-duplicate customer records via MDM rules

### Sprint 3 — Medium-term (Reference Data & Security)
- Recover/default 591 invalid country codes
- Trim whitespace and normalise casing in 593 name records
- Implement AES-256 column-level encryption for 8 GDPR fields
- Add `CHECK` constraints and `UNIQUE INDEX` to prevent future issues

---

## Key SQL Patterns Used

```sql
-- Exact duplicate detection
SELECT customer_id, COUNT(*) AS occurrence_count
FROM customers
GROUP BY customer_id
HAVING COUNT(*) > 1;

-- Near-duplicate detection (name + email normalisation)
SELECT LOWER(TRIM(first_name)), LOWER(TRIM(last_name)), LOWER(TRIM(email)),
       COUNT(DISTINCT customer_id) AS id_count
FROM customers
GROUP BY 1, 2, 3
HAVING COUNT(DISTINCT customer_id) > 1;

-- Email format classification
SELECT customer_id, email,
    CASE
        WHEN email NOT LIKE '%@%'    THEN 'Missing @ symbol'
        WHEN email LIKE '%@@%'       THEN 'Multiple @ symbols'
        WHEN email LIKE '%@'         THEN 'Missing domain'
        WHEN email NOT LIKE '%.%'    THEN 'Missing TLD'
        WHEN email LIKE '% %'        THEN 'Contains spaces'
        ELSE 'Valid'
    END AS email_status
FROM customers;

-- Master DQ scorecard (single-query summary)
SELECT
    COUNT(*) - COUNT(DISTINCT customer_id)   AS exact_duplicates,
    SUM(CASE WHEN email IS NULL THEN 1 END)  AS null_emails,
    SUM(CASE WHEN phone NOT LIKE '+%' AND phone IS NOT NULL THEN 1 END) AS non_e164_phones,
    SUM(CASE WHEN lifetime_value < 0 THEN 1 END) AS negative_ltv,
    SUM(CASE WHEN registration_date > DATE('now') THEN 1 END) AS future_dates
FROM customers;
```

---

## Files in This Project

| File | Description |
|---|---|
| `customers_raw.csv` | Raw mock dataset (10,046 rows, 20 columns) |
| `customers.db` | SQLite database |
| `dq_framework_sql.sql` | Standalone SQL framework (11 sections, fully commented) |
| `generate_dataset.py` | Dataset generator with intentional quality issues |
| `dq_checks.py` | Python DQ check engine (executes SQL via sqlite3) |
| `build_excel_report.py` | Excel audit report builder (openpyxl) |
| `DQ_Audit_Report_Customer_Dataset.xlsx` | **Main deliverable** — 12-sheet audit report |
| `charts/chart1_issue_overview.png` | Issues by category (horizontal bar) |
| `charts/chart2_null_analysis.png` | NULL analysis per column |
| `charts/chart3_format_issues.png` | Email & phone format donut charts |
| `charts/chart4_gdpr_risk.png` | GDPR field null & format exposure |
| `charts/chart5_remediation_roadmap.png` | Sprint plan Gantt chart |
| `charts/chart6_scorecard.png` | Executive KPI scorecard |

---

## Skills Demonstrated

- **SQL** — complex aggregations, window functions, CASE logic, self-joins, GROUP BY/HAVING
- **Data Quality Engineering** — completeness, validity, consistency, uniqueness, timeliness checks
- **GDPR / Data Governance** — PII classification, risk assessment, retention policy design
- **Python** — pandas, sqlite3, openpyxl, matplotlib for end-to-end pipeline automation
- **Excel Reporting** — conditional formatting, pivot tables, embedded charts, multi-sheet workbooks
- **Remediation Design** — prioritised sprint planning with executable fix scripts and preventive constraints

---

*Generated with a fully automated Python pipeline — reproducible end-to-end from raw data to audit report.*
