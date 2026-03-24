"""
Mock Customer Dataset Generator
Produces 10,500+ rows with intentional data quality issues:
  - Duplicate records (exact + near-duplicate)
  - Null / missing values in key fields
  - Email format inconsistencies
  - Phone number format inconsistencies
  - Date format inconsistencies
  - Invalid country codes
  - GDPR-sensitive fields: email, phone, DOB, national_id, IP address
"""

import random
import string
import uuid
import sqlite3
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import os

random.seed(42)
np.random.seed(42)

# ── helpers ──────────────────────────────────────────────────────────────────

FIRST_NAMES = [
    "James","Mary","John","Patricia","Robert","Jennifer","Michael","Linda",
    "William","Barbara","David","Elizabeth","Richard","Susan","Joseph","Jessica",
    "Thomas","Sarah","Charles","Karen","Christopher","Lisa","Daniel","Nancy",
    "Matthew","Betty","Anthony","Margaret","Mark","Sandra","Donald","Ashley",
    "Steven","Dorothy","Paul","Kimberly","Andrew","Emily","Kenneth","Donna",
    "George","Michelle","Joshua","Carol","Kevin","Amanda","Brian","Melissa",
    "Edward","Deborah","Ronald","Stephanie","Timothy","Rebecca","Jason","Sharon",
    "Jeffrey","Laura","Ryan","Cynthia","Jacob","Kathleen","Gary","Amy",
    "Nicholas","Angela","Eric","Shirley","Jonathan","Anna","Stephen","Brenda",
    "Larry","Pamela","Justin","Emma","Scott","Nicole","Brandon","Helen",
    "Benjamin","Samantha","Samuel","Katherine","Raymond","Christine","Gregory",
    "Debra","Frank","Rachel","Alexander","Carolyn","Patrick","Janet","Jack",
    "Catherine","Dennis","Maria","Jerry","Heather","Tyler","Diane","Aaron",
    "Julie","Jose","Joyce","Henry","Victoria","Adam","Kelly","Douglas","Christina"
]

LAST_NAMES = [
    "Smith","Johnson","Williams","Brown","Jones","Garcia","Miller","Davis",
    "Rodriguez","Martinez","Hernandez","Lopez","Gonzalez","Wilson","Anderson",
    "Thomas","Taylor","Moore","Jackson","Martin","Lee","Perez","Thompson",
    "White","Harris","Sanchez","Clark","Ramirez","Lewis","Robinson","Walker",
    "Young","Allen","King","Wright","Scott","Torres","Nguyen","Hill","Flores",
    "Green","Adams","Nelson","Baker","Hall","Rivera","Campbell","Mitchell",
    "Carter","Roberts","Turner","Phillips","Evans","Collins","Stewart","Morris",
    "Murphy","Cook","Rogers","Morgan","Peterson","Cooper","Reed","Bailey",
    "Bell","Gomez","Kelly","Howard","Ward","Cox","Diaz","Richardson","Wood",
    "Watson","Brooks","Bennett","Gray","James","Reyes","Cruz","Hughes","Price",
    "Myers","Long","Foster","Sanders","Ross","Morales","Powell","Sullivan",
    "Russell","Ortiz","Jenkins","Gutierrez","Perry","Butler","Barnes","Fisher"
]

DOMAINS = [
    "gmail.com","yahoo.com","hotmail.com","outlook.com","icloud.com",
    "aol.com","protonmail.com","mail.com","live.com","msn.com",
    "company.com","business.org","enterprise.net","corp.io","work.co"
]

COUNTRIES = ["US","GB","DE","FR","CA","AU","NL","SE","NO","DK","IT","ES","PL","BR","IN"]
COUNTRY_NAMES = {
    "US":"United States","GB":"United Kingdom","DE":"Germany","FR":"France",
    "CA":"Canada","AU":"Australia","NL":"Netherlands","SE":"Sweden",
    "NO":"Norway","DK":"Denmark","IT":"Italy","ES":"Spain","PL":"Poland",
    "BR":"Brazil","IN":"India"
}
INVALID_COUNTRY_CODES = ["XX","ZZ","EU","AA","QQ","00","--","N/A","na","unknown"]

CITIES_BY_COUNTRY = {
    "US": ["New York","Los Angeles","Chicago","Houston","Phoenix","Philadelphia"],
    "GB": ["London","Manchester","Birmingham","Leeds","Glasgow","Liverpool"],
    "DE": ["Berlin","Hamburg","Munich","Cologne","Frankfurt","Stuttgart"],
    "FR": ["Paris","Marseille","Lyon","Toulouse","Nice","Nantes"],
    "CA": ["Toronto","Montreal","Vancouver","Calgary","Ottawa","Edmonton"],
    "AU": ["Sydney","Melbourne","Brisbane","Perth","Adelaide","Canberra"],
    "NL": ["Amsterdam","Rotterdam","The Hague","Utrecht","Eindhoven","Groningen"],
    "SE": ["Stockholm","Gothenburg","Malmö","Uppsala","Västerås","Örebro"],
    "NO": ["Oslo","Bergen","Trondheim","Stavanger","Drammen","Fredrikstad"],
    "DK": ["Copenhagen","Aarhus","Odense","Aalborg","Esbjerg","Randers"],
    "IT": ["Rome","Milan","Naples","Turin","Palermo","Genoa"],
    "ES": ["Madrid","Barcelona","Valencia","Seville","Zaragoza","Málaga"],
    "PL": ["Warsaw","Kraków","Łódź","Wrocław","Poznań","Gdańsk"],
    "BR": ["São Paulo","Rio de Janeiro","Brasília","Salvador","Fortaleza","Manaus"],
    "IN": ["Mumbai","Delhi","Bangalore","Hyderabad","Chennai","Kolkata"],
}

SUBSCRIPTION_TIERS = ["Free","Basic","Pro","Enterprise"]
ACCOUNT_STATUS   = ["Active","Inactive","Suspended","Pending"]
GENDERS          = ["M","F","Non-binary","Prefer not to say"]

def rand_date(start_year=1950, end_year=2005):
    start = datetime(start_year, 1, 1)
    end   = datetime(end_year, 12, 31)
    return start + timedelta(days=random.randint(0, (end - start).days))

def rand_reg_date(start_year=2015, end_year=2025):
    start = datetime(start_year, 1, 1)
    end   = datetime(end_year, 12, 31)
    return start + timedelta(days=random.randint(0, (end - start).days))

def rand_phone_clean(country):
    """Return a clean E.164-style phone number."""
    prefixes = {"US":"+1","GB":"+44","DE":"+49","FR":"+33","CA":"+1",
                "AU":"+61","NL":"+31","SE":"+46","NO":"+47","DK":"+45",
                "IT":"+39","ES":"+34","PL":"+48","BR":"+55","IN":"+91"}
    prefix = prefixes.get(country, "+1")
    number = "".join([str(random.randint(0,9)) for _ in range(9)])
    return f"{prefix}{number}"

def corrupt_phone(phone):
    """Introduce a random phone format inconsistency."""
    style = random.choice(["dashes","spaces","no_plus","parentheses","letters","short","long"])
    digits = phone.replace("+","").replace("-","").replace(" ","").replace("(","").replace(")","")
    if style == "dashes":
        return f"{digits[:3]}-{digits[3:6]}-{digits[6:]}"
    elif style == "spaces":
        return f"{digits[:3]} {digits[3:6]} {digits[6:]}"
    elif style == "no_plus":
        return digits
    elif style == "parentheses":
        return f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"
    elif style == "letters":
        return phone + "ext." + str(random.randint(100,999))
    elif style == "short":
        return digits[:7]
    else:
        return digits + str(random.randint(0,9))

def make_email(first, last, domain=None):
    d = domain or random.choice(DOMAINS)
    style = random.choice(["dot","underscore","first_only","initials","number"])
    if style == "dot":
        return f"{first.lower()}.{last.lower()}@{d}"
    elif style == "underscore":
        return f"{first.lower()}_{last.lower()}@{d}"
    elif style == "first_only":
        return f"{first.lower()}@{d}"
    elif style == "initials":
        return f"{first[0].lower()}{last.lower()}@{d}"
    else:
        return f"{first.lower()}{last.lower()}{random.randint(1,999)}@{d}"

def corrupt_email(email):
    """Introduce a random email format inconsistency."""
    style = random.choice(["no_at","double_at","no_domain","spaces","uppercase","missing_tld"])
    if style == "no_at":
        return email.replace("@","")
    elif style == "double_at":
        return email.replace("@","@@")
    elif style == "no_domain":
        return email.split("@")[0] + "@"
    elif style == "spaces":
        return email.replace(".", " ")
    elif style == "uppercase":
        return email.upper()
    elif style == "missing_tld":
        parts = email.split(".")
        return ".".join(parts[:-1])
    return email

def rand_ip():
    return f"{random.randint(1,254)}.{random.randint(0,255)}.{random.randint(0,255)}.{random.randint(1,254)}"

def rand_national_id():
    return "".join([str(random.randint(0,9)) for _ in range(9)])

# ── generate clean base records ───────────────────────────────────────────────

N_BASE = 9800   # clean base records
N_TOTAL_TARGET = 10500

records = []
customer_ids = set()

for i in range(N_BASE):
    cid = str(uuid.uuid4())[:8].upper()
    while cid in customer_ids:
        cid = str(uuid.uuid4())[:8].upper()
    customer_ids.add(cid)

    first  = random.choice(FIRST_NAMES)
    last   = random.choice(LAST_NAMES)
    country = random.choice(COUNTRIES)
    city    = random.choice(CITIES_BY_COUNTRY[country])
    dob     = rand_date()
    reg_dt  = rand_reg_date()

    records.append({
        "customer_id"     : cid,
        "first_name"      : first,
        "last_name"       : last,
        "email"           : make_email(first, last),
        "phone"           : rand_phone_clean(country),
        "date_of_birth"   : dob.strftime("%Y-%m-%d"),
        "gender"          : random.choice(GENDERS),
        "country_code"    : country,
        "country_name"    : COUNTRY_NAMES[country],
        "city"            : city,
        "postal_code"     : "".join([str(random.randint(0,9)) for _ in range(5)]),
        "national_id"     : rand_national_id(),
        "ip_address"      : rand_ip(),
        "subscription_tier": random.choice(SUBSCRIPTION_TIERS),
        "account_status"  : random.choice(ACCOUNT_STATUS),
        "registration_date": reg_dt.strftime("%Y-%m-%d"),
        "last_login_date" : (reg_dt + timedelta(days=random.randint(0,365))).strftime("%Y-%m-%d"),
        "lifetime_value"  : round(random.uniform(0, 5000), 2),
        "num_orders"      : random.randint(0, 200),
        "marketing_opt_in": random.choice([True, False]),
    })

df = pd.DataFrame(records)

# ── INJECT DATA QUALITY ISSUES ────────────────────────────────────────────────

print(f"Base records: {len(df)}")

# 1. NULL VALUES — inject into ~8% of rows across multiple columns
null_fields = ["email","phone","date_of_birth","country_code","city","postal_code",
               "national_id","last_login_date","gender","subscription_tier"]
for field in null_fields:
    null_idx = df.sample(frac=0.04, random_state=random.randint(0,9999)).index
    df.loc[null_idx, field] = np.nan

# 2. EMAIL FORMAT ISSUES — corrupt ~5% of non-null emails
email_mask = df["email"].notna()
corrupt_email_idx = df[email_mask].sample(frac=0.05, random_state=7).index
df.loc[corrupt_email_idx, "email"] = df.loc[corrupt_email_idx, "email"].apply(corrupt_email)

# 3. PHONE FORMAT ISSUES — corrupt ~6% of non-null phones
phone_mask = df["phone"].notna()
corrupt_phone_idx = df[phone_mask].sample(frac=0.06, random_state=13).index
df.loc[corrupt_phone_idx, "phone"] = df.loc[corrupt_phone_idx, "phone"].apply(corrupt_phone)

# 4. DATE FORMAT ISSUES — mix formats in ~4% of DOB rows
dob_mask = df["date_of_birth"].notna()
dob_corrupt_idx = df[dob_mask].sample(frac=0.04, random_state=17).index
def corrupt_date(d):
    try:
        dt = datetime.strptime(d, "%Y-%m-%d")
        style = random.choice(["us","eu","slash","no_sep","text_month"])
        if style == "us":    return dt.strftime("%m/%d/%Y")
        if style == "eu":    return dt.strftime("%d/%m/%Y")
        if style == "slash": return dt.strftime("%Y/%m/%d")
        if style == "no_sep":return dt.strftime("%Y%m%d")
        if style == "text_month": return dt.strftime("%d %b %Y")
    except:
        return d
    return d
df.loc[dob_corrupt_idx, "date_of_birth"] = df.loc[dob_corrupt_idx, "date_of_birth"].apply(corrupt_date)

# 5. INVALID COUNTRY CODES — replace ~2% with garbage values
cc_idx = df.sample(frac=0.02, random_state=23).index
df.loc[cc_idx, "country_code"] = [random.choice(INVALID_COUNTRY_CODES) for _ in range(len(cc_idx))]

# 6. EXACT DUPLICATES — duplicate ~1.5% of rows with same customer_id
dup_exact_src = df.sample(frac=0.015, random_state=31)
df = pd.concat([df, dup_exact_src], ignore_index=True)

# 7. NEAR-DUPLICATES — same name+email, different customer_id (~1%)
near_dup_src = df.sample(frac=0.01, random_state=37).copy()
near_dup_src["customer_id"] = [str(uuid.uuid4())[:8].upper() for _ in range(len(near_dup_src))]
near_dup_src["registration_date"] = near_dup_src["registration_date"].apply(
    lambda d: (datetime.strptime(d, "%Y-%m-%d") + timedelta(days=random.randint(1,30))).strftime("%Y-%m-%d")
    if pd.notna(d) else d
)
df = pd.concat([df, near_dup_src], ignore_index=True)

# 8. FUTURE DATES — a few registration dates in the future
future_idx = df.sample(n=50, random_state=41).index
df.loc[future_idx, "registration_date"] = [
    (datetime.now() + timedelta(days=random.randint(1,365))).strftime("%Y-%m-%d")
    for _ in range(50)
]

# 9. NEGATIVE / IMPOSSIBLE VALUES
neg_idx = df.sample(n=80, random_state=43).index
df.loc[neg_idx, "lifetime_value"] = df.loc[neg_idx, "lifetime_value"].apply(lambda x: -abs(x))
neg_orders_idx = df.sample(n=40, random_state=47).index
df.loc[neg_orders_idx, "num_orders"] = -1

# 10. WHITESPACE / CASE ISSUES in name fields
ws_idx = df.sample(frac=0.03, random_state=53).index
df.loc[ws_idx, "first_name"] = df.loc[ws_idx, "first_name"].apply(lambda x: "  " + x + "  " if pd.notna(x) else x)
case_idx = df.sample(frac=0.03, random_state=59).index
df.loc[case_idx, "last_name"] = df.loc[case_idx, "last_name"].apply(lambda x: x.upper() if pd.notna(x) else x)

print(f"Total records after injection: {len(df)}")
print(df.dtypes)
print(df.head(3))

# ── Save to CSV and SQLite ────────────────────────────────────────────────────

os.makedirs("/home/ubuntu/dq_framework", exist_ok=True)
df.to_csv("/home/ubuntu/dq_framework/customers_raw.csv", index=False)

conn = sqlite3.connect("/home/ubuntu/dq_framework/customers.db")
df.to_sql("customers", conn, if_exists="replace", index=False)
conn.close()

print("\nDataset saved:")
print("  CSV  -> /home/ubuntu/dq_framework/customers_raw.csv")
print("  SQLite -> /home/ubuntu/dq_framework/customers.db")
print(f"  Shape: {df.shape}")
