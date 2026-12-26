"""Create the synthetic dataset. Every partner and number here is invented.

The data is built clean first, then problems are planted on purpose. Each
planted problem is written to planted_issues.csv, so the tests can prove the
quality checks find all of them and flag nothing else.
"""

import csv
import random

from . import config

# (id, name, line, home currency, regions, yearly premium in USD, usual loss ratio)
PARTNERS = [
    ("P01", "Harbourline Marine", "Marine", "GBP", ("UK", "Europe"), 24e6, 0.55),
    ("P02", "Tidewater Specialty", "Marine", "USD", ("Asia Pacific", "Middle East and Africa"), 18e6, 0.61),
    ("P03", "Cipherguard Underwriting", "Cyber", "USD", ("North America", "Europe"), 21e6, 0.48),
    ("P04", "Lattice Cyber Partners", "Cyber", "EUR", ("Europe", "UK"), 12e6, 0.66),
    ("P05", "Stonebridge Property", "Property", "USD", ("North America", "Latin America"), 36e6, 0.63),
    ("P06", "Alder Ridge Risk", "Property", "GBP", ("UK", "Europe"), 22e6, 0.52),
    ("P07", "Coral Bay Property", "Property", "USD", ("Latin America", "Asia Pacific"), 17e6, 0.74),
    ("P08", "Kestrel Casualty", "Casualty", "USD", ("North America", "UK"), 26e6, 0.69),
    ("P09", "Meridian Liability", "Casualty", "EUR", ("Europe", "Asia Pacific"), 15e6, 0.58),
]

# Made-up exchange rates: how many USD one unit of each currency is worth.
FX = {2023: {"USD": 1.0, "GBP": 1.24, "EUR": 1.08},
      2024: {"USD": 1.0, "GBP": 1.28, "EUR": 1.09},
      2025: {"USD": 1.0, "GBP": 1.32, "EUR": 1.14}}

FIELDS = ["record_id", "partner_id", "quarter", "line_of_business", "region",
          "currency", "gross_premium", "claims_incurred", "claim_count", "loss_ratio"]


def clean_rows(rng):
    """One row per partner, region and quarter."""
    rows = []
    for pid, _, line, ccy, regions, annual, base_lr in PARTNERS:
        for year_index, year in enumerate(config.YEARS):
            for q in range(1, 5):
                for region, split in zip(regions, (0.65, 0.35)):
                    growth = 1 + 0.07 * year_index
                    usd = annual * growth * split / 4 * rng.uniform(0.9, 1.1)
                    premium = round(usd / FX[year][ccy], 2)
                    ratio = max(0.15, rng.gauss(base_lr, 0.08))
                    # Two planted "events" so the data has a story to find.
                    if pid == "P07" and year == 2024 and q == 3:
                        ratio += 0.55   # storm season
                    if pid == "P04" and year == 2025 and q == 2:
                        ratio += 0.40   # ransomware cluster
                    claims = round(premium * ratio, 2)
                    rows.append({
                        "record_id": f"R{len(rows) + 1:04d}", "partner_id": pid,
                        "quarter": f"{year}-Q{q}", "line_of_business": line,
                        "region": region, "currency": ccy,
                        "gross_premium": premium, "claims_incurred": claims,
                        "claim_count": max(1, int(claims / rng.uniform(40000, 90000))),
                        "loss_ratio": round(claims / premium, 4),
                    })
    return rows


def plant_issues(rows, rng):
    """Damage a few rows on purpose and keep a note of each one."""
    planted = []
    # Each issue gets its own row, so no row carries two problems.
    targets = iter(rng.sample(range(len(rows)), 16))

    def damage(issue, **changes):
        row = rows[next(targets)]
        row.update(changes)
        planted.append({"record_id": row["record_id"], "issue": issue})
        return row

    for _ in range(2):
        damage("missing_premium", gross_premium="", loss_ratio="")
    for _ in range(2):
        damage("missing_claims", claims_incurred="", loss_ratio="")
    damage("missing_region", region="")
    damage("missing_currency", currency="")
    for code in ("usd", "gbp "):
        row = rows[next(targets)]
        # Keep the same money, just written untidily.
        row["currency"] = row["currency"].lower() + (" " if code.endswith(" ") else "")
        planted.append({"record_id": row["record_id"], "issue": "untidy_currency_code"})
    for _ in range(3):
        # Sent in a currency the partner does not normally use.
        index = next(targets)
        row = rows[index]
        year = int(row["quarter"][:4])
        other = "EUR" if row["currency"] != "EUR" else "GBP"
        factor = FX[year][row["currency"]] / FX[year][other]
        row["currency"] = other
        for field in ("gross_premium", "claims_incurred"):
            row[field] = round(row[field] * factor, 2)
        planted.append({"record_id": row["record_id"], "issue": "unusual_currency"})
    for _ in range(2):
        row = rows[next(targets)]
        row["loss_ratio"] = round(row["loss_ratio"] + 0.25, 4)
        planted.append({"record_id": row["record_id"], "issue": "loss_ratio_mismatch"})
    row = rows[next(targets)]
    row["gross_premium"] = -row["gross_premium"]
    row["loss_ratio"] = round(row["claims_incurred"] / row["gross_premium"], 4)
    planted.append({"record_id": row["record_id"], "issue": "negative_premium"})

    # Exact copies (same record sent twice) and a conflicting copy.
    used = {p["record_id"] for p in planted}
    spare = [r for r in rows if r["record_id"] not in used]
    first, second, third = rng.sample(spare, 3)
    for row in (first, second):
        rows.append(dict(row))
        planted.append({"record_id": row["record_id"], "issue": "exact_duplicate"})
    conflict = dict(third)
    conflict["record_id"] = "R9001"
    conflict["claims_incurred"] = round(conflict["claims_incurred"] * 1.3, 2)
    conflict["loss_ratio"] = round(conflict["claims_incurred"] / conflict["gross_premium"], 4)
    rows.append(conflict)
    for record_id in (third["record_id"], "R9001"):
        planted.append({"record_id": record_id, "issue": "conflicting_duplicate"})
    return planted


def write_csv(path, fields, rows):
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def generate(seed=7):
    """Write all CSV files. The same seed always gives the same data."""
    rng = random.Random(seed)
    config.DATA_DIR.mkdir(exist_ok=True)
    rows = clean_rows(rng)
    planted = plant_issues(rows, rng)
    write_csv(config.RAW_CSV, FIELDS, rows)
    write_csv(config.PLANTED_CSV, ["record_id", "issue"], planted)
    write_csv(config.PARTNERS_CSV,
              ["partner_id", "partner_name", "line_of_business", "home_currency"],
              [{"partner_id": p[0], "partner_name": p[1], "line_of_business": p[2],
                "home_currency": p[3]} for p in PARTNERS])
    write_csv(config.FX_CSV, ["year", "currency", "usd_per_unit"],
              [{"year": y, "currency": c, "usd_per_unit": r}
               for y, rates in FX.items() for c, r in rates.items()])
    return len(rows), len(planted)


if __name__ == "__main__":
    print("rows: %d, planted issues: %d" % generate())
