"""Check the raw data before anyone uses it, then build the database.

Two outcomes for a bad row:
  quarantine  the row is left out, because guessing would change the numbers
  warn        the row is safe to use after an obvious fix, and we say so
"""

import csv
import sqlite3
from collections import defaultdict

from . import config

KEY = ("partner_id", "quarter", "line_of_business", "region")


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def check_rows(rows, partners):
    """Return (rows that are safe to use, list of issues found)."""
    home = {p["partner_id"]: p["home_currency"] for p in partners}
    issues, keep, seen = [], [], set()

    def flag(row, issue, action, detail):
        issues.append({"record_id": row["record_id"], "partner_id": row["partner_id"],
                       "quarter": row["quarter"], "issue": issue,
                       "action": action, "detail": detail})

    # 1. Exact duplicates: keep the first copy only.
    unique = []
    for row in rows:
        fingerprint = tuple(row.values())
        if fingerprint in seen:
            flag(row, "exact_duplicate", "drop copy", "Same record received twice")
        else:
            seen.add(fingerprint)
            unique.append(row)

    # 2. Conflicting duplicates: same key, different figures. A person must choose.
    groups = defaultdict(list)
    for row in unique:
        if row["region"]:
            groups[tuple(row[k] for k in KEY)].append(row)
    conflicted = {r["record_id"] for g in groups.values() if len(g) > 1 for r in g}

    # 3. Row by row checks.
    for row in unique:
        row = dict(row)
        blocked = False
        if row["record_id"] in conflicted:
            flag(row, "conflicting_duplicate", "quarantine",
                 "Two different figures for the same partner, quarter and region")
            blocked = True
        for field, label in (("gross_premium", "premium"), ("claims_incurred", "claims"),
                             ("region", "region"), ("currency", "currency")):
            if not row[field].strip():
                flag(row, f"missing_{label}", "quarantine", f"No {label} given")
                blocked = True
        code = row["currency"].strip().upper()
        if code and code != row["currency"]:
            flag(row, "untidy_currency_code", "warn", f"'{row['currency']}' read as {code}")
            row["currency"] = code
        if code and code not in config.VALID_CURRENCIES:
            flag(row, "unknown_currency", "quarantine", f"Unknown currency {code}")
            blocked = True
        elif code and code != home[row["partner_id"]]:
            flag(row, "unusual_currency", "warn",
                 f"Sent in {code}, partner usually reports in {home[row['partner_id']]}")
        if row["gross_premium"] and float(row["gross_premium"]) <= 0:
            flag(row, "negative_premium", "quarantine", "Premium is zero or negative")
            blocked = True
        if blocked:
            continue
        true_ratio = float(row["claims_incurred"]) / float(row["gross_premium"])
        if not row["loss_ratio"] or abs(float(row["loss_ratio"]) - true_ratio) > 0.005:
            flag(row, "loss_ratio_mismatch", "warn",
                 f"Reported {row['loss_ratio'] or 'nothing'}, recalculated {true_ratio:.4f}")
        row["loss_ratio"] = round(true_ratio, 4)
        keep.append(row)
    return keep, issues


SCHEMA = """
CREATE TABLE partners (partner_id TEXT PRIMARY KEY, partner_name TEXT,
    line_of_business TEXT, home_currency TEXT);
CREATE TABLE performance (record_id TEXT PRIMARY KEY, partner_id TEXT, partner_name TEXT,
    year INTEGER, quarter TEXT, line_of_business TEXT, region TEXT,
    original_currency TEXT, premium_usd REAL, claims_usd REAL, claim_count INTEGER);
CREATE TABLE quality_issues (record_id TEXT, partner_id TEXT, quarter TEXT,
    issue TEXT, action TEXT, detail TEXT);
"""


def build_database(db_path=None):
    """Check the CSVs and load only the safe rows, all converted to USD."""
    db_path = db_path or config.DB_PATH
    partners = read_csv(config.PARTNERS_CSV)
    names = {p["partner_id"]: p["partner_name"] for p in partners}
    rates = {(int(r["year"]), r["currency"]): float(r["usd_per_unit"])
             for r in read_csv(config.FX_CSV)}
    keep, issues = check_rows(read_csv(config.RAW_CSV), partners)

    db_path.unlink(missing_ok=True)
    db = sqlite3.connect(db_path)
    db.executescript(SCHEMA)
    db.executemany("INSERT INTO partners VALUES (:partner_id, :partner_name, "
                   ":line_of_business, :home_currency)", partners)
    for row in keep:
        year = int(row["quarter"][:4])
        rate = rates[(year, row["currency"])]
        db.execute("INSERT INTO performance VALUES (?,?,?,?,?,?,?,?,?,?,?)", (
            row["record_id"], row["partner_id"], names[row["partner_id"]], year,
            row["quarter"], row["line_of_business"], row["region"], row["currency"],
            round(float(row["gross_premium"]) * rate, 2),
            round(float(row["claims_incurred"]) * rate, 2), int(row["claim_count"])))
    db.executemany("INSERT INTO quality_issues VALUES (:record_id, :partner_id, "
                   ":quarter, :issue, :action, :detail)", issues)
    db.commit()
    db.close()
    return len(keep), issues
