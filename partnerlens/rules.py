"""Concentration limits. Plain arithmetic, on purpose: no AI is involved."""

from . import config
from .sql_agent import run_select

LABELS = {"line_of_business": "Line of business", "region": "Region",
          "partner_name": "Partner"}


def concentration(year=config.LATEST_YEAR, db_path=None):
    """Share of premium for every line, region and partner, with a status."""
    results = []
    for column, limit in config.LIMITS.items():
        # column comes from our own config, never from a user.
        _, rows = run_select(
            f"SELECT {column}, SUM(premium_usd), SUM(premium_usd) / "
            f"(SELECT SUM(premium_usd) FROM performance WHERE year = ?) "
            f"FROM performance WHERE year = ? GROUP BY {column} ORDER BY 2 DESC",
            (year, year), db_path)
        for name, premium, share in rows:
            if share > limit:
                status = config.ESCALATE
            elif share > limit - 0.02:
                status = "Watch: close to limit"
            else:
                status = "Within limit"
            results.append({"type": LABELS[column], "name": name, "premium_usd": premium,
                            "share": share, "limit": limit, "status": status})
    return results


def breaches(year=config.LATEST_YEAR, db_path=None):
    return [r for r in concentration(year, db_path) if r["status"] == config.ESCALATE]
