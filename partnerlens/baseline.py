"""The non-AI baseline: fixed SQL chosen by keywords, plus plain keyword search.

It is also what the app uses when no model is configured.
"""

import re

from . import config, generate, rag
from .sql_agent import run_select

LINES = ["Marine", "Cyber", "Property", "Casualty"]
REGIONS = ["North America", "Latin America", "Asia Pacific", "Middle East and Africa",
           "Europe", "UK"]
MEASURES = {
    "loss ratio": "ROUND(SUM(claims_usd) / SUM(premium_usd), 4)",
    "claim count": "SUM(claim_count)",
    "number of claims": "SUM(claim_count)",
    "how many claims": "SUM(claim_count)",
    "premium": "ROUND(SUM(premium_usd), 2)",
    "claims": "ROUND(SUM(claims_usd), 2)",
}
GROUPS = {"partner": "partner_name", "line": "line_of_business", "region": "region",
          "quarter": "quarter", "year": "year"}


def build_query(question):
    """Return (sql, parameters, description), or None if no pattern fits."""
    text = question.lower()

    if re.search(r"quarantin|excluded|left out|data.quality|duplicate|missing", text):
        if "duplicate" in text:
            return ("SELECT COUNT(*) FROM quality_issues WHERE issue LIKE '%duplicate'", [],
                    "Duplicate issues")
        if "missing" in text:
            return ("SELECT COUNT(*) FROM quality_issues WHERE issue LIKE 'missing%'", [],
                    "Missing-value issues")
        return ("SELECT COUNT(DISTINCT record_id) FROM quality_issues WHERE action = 'quarantine'",
                [], "Quarantined records")
    if "how many partners" in text:
        line = next((l for l in LINES if l.lower() in text), None)
        where = " WHERE line_of_business = ?" if line else ""
        return (f"SELECT COUNT(*) FROM partners{where}", [line] if line else [], "Partners")

    # Refuse years we hold no data for, instead of quietly ignoring them.
    if any(int(y) not in config.YEARS for y in re.findall(r"\b(20\d\d)\b", text)):
        return None

    measure = next((m for m in MEASURES if m in text), None)
    if not measure:
        return None

    filters, params, described = [], [], []

    def add(column, value):
        filters.append(f"{column} = ?")
        params.append(value)
        described.append(str(value))

    for partner_id in sorted(rag.names_in(question)):
        add("partner_id", partner_id)
        described[-1] = next(p[1] for p in generate.PARTNERS if p[0] == partner_id)
    for line in LINES:
        # Ignore words that are only part of a partner's name.
        if re.search(rf"\b{line.lower()}\b", text) and not rag.names_in(question):
            add("line_of_business", line)
    for region in REGIONS:
        if re.search(rf"\b{region.lower()}\b", text):
            add("region", region)
    quarter = re.search(r"\bq([1-4])\b", text)
    year = re.search(r"\b(202[3-5])\b", text)
    if quarter:
        add("quarter", f"{year.group(1) if year else config.LATEST_YEAR}-Q{quarter.group(1)}")
    elif year:
        add("year", int(year.group(1)))

    select = MEASURES[measure]
    where = f" WHERE {' AND '.join(filters)}" if filters else ""
    title = f"{measure.capitalize()} ({', '.join(described) or 'all data'})"

    group = next((c for word, c in GROUPS.items()
                  if re.search(rf"(which|by|per|each) {word}", text)), None)
    if group:
        order = "ASC" if re.search(r"lowest|smallest|least|best", text) else "DESC"
        return (f"SELECT {group}, {select} FROM performance{where} GROUP BY {group} "
                f"ORDER BY 2 {order}", params, title)
    return f"SELECT {select} FROM performance{where}", params, title


def format_value(value, title):
    if value is None:
        return "no data"
    if title.startswith("Loss ratio"):
        return f"{value:.1%}"
    if title.startswith(("Premium", "Claims (")):
        return f"USD {value:,.0f}"
    return f"{value:,}" if isinstance(value, (int, float)) else str(value)


def data_answer(question, db_path=None):
    built = build_query(question)
    if not built:
        return {"status": "refused", "sql": None,
                "answer": "Rules mode has no fixed query for that question."}
    sql, params, title = built
    columns, rows = run_select(sql, params, db_path)
    if not rows or rows[0][-1] is None:
        text = f"{title}: no matching records."
    elif len(rows[0]) == 2:
        text = f"{title}. First in order: {rows[0][0]} at {format_value(rows[0][1], title)}."
    else:
        text = f"{title}: {format_value(rows[0][0], title)}."
    shown = sql + (f"   -- values: {params}" if params else "")
    return {"status": "answered", "answer": text, "sql": shown,
            "columns": columns, "rows": rows}


def keyword_search(question, passages):
    """The plainest possible search: count shared words across every report."""
    query = set(rag.words(question))
    best = max(passages, key=lambda p: len(query & set(rag.words(p["text"]))), default=None)
    if not best or not query & set(rag.words(best["text"])):
        return {"status": "refused", "sources": [], "answer": "No report matched."}
    return {"status": "answered", "sources": [rag.cite(best)],
            "answer": f"{best['text']} [{best['file']}]"}
