"""Turn a plain-English question into SQL, run it safely, and explain it.

The model is never trusted. Its SQL runs on a read-only connection, and SQLite
itself refuses anything that is not a read from the three allowed tables.
"""

import json
import re
import sqlite3
import time

from . import config

ALLOWED_TABLES = {"partners", "performance", "quality_issues"}
MAX_ROWS = 100

SQL_PROMPT = """You write one SQLite SELECT statement to answer a question.

Tables:
partners(partner_id, partner_name, line_of_business, home_currency)
performance(record_id, partner_id, partner_name, year, quarter, line_of_business,
            region, original_currency, premium_usd, claims_usd, claim_count)
quality_issues(record_id, partner_id, quarter, issue, action, detail)

Facts:
- quarter looks like '2025-Q2'. Years are 2023 to 2025; 2025 is the latest.
- line_of_business: Marine, Cyber, Property, Casualty.
- region: UK, Europe, North America, Latin America, Asia Pacific, Middle East and Africa.
- Money is already in USD. Never convert it again.
- Loss ratio is SUM(claims_usd) / SUM(premium_usd). Never average ratios.
- quality_issues.action is 'quarantine' (row left out), 'warn' or 'drop copy'.

Reply with JSON only: {"sql": "..."}.
If the tables cannot answer the question, reply {"sql": null, "reason": "..."}."""

EXPLAIN_PROMPT = """Explain a query result to an insurance analyst in one to three
plain sentences. Use only the numbers in the result. Do not guess causes, do not
give advice, and do not make underwriting decisions."""


class UnsafeSQL(Exception):
    pass


def _authorise(action, arg1, arg2, db_name, trigger):
    """SQLite calls this for every operation a statement wants to perform."""
    if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_FUNCTION):
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ and arg1 in ALLOWED_TABLES:
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def run_select(sql, params=(), db_path=None):
    """Run one read-only query and return (column names, rows)."""
    path = (db_path or config.DB_PATH).resolve()
    db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    try:
        db.set_authorizer(_authorise)
        started = time.monotonic()
        # Stop queries that run for more than a few seconds.
        db.set_progress_handler(lambda: time.monotonic() - started > 3, 1000)
        cursor = db.execute(sql, params)   # refuses more than one statement
        if cursor.description is None:
            raise UnsafeSQL("Only SELECT queries are allowed")
        columns = [c[0] for c in cursor.description]
        return columns, [list(r) for r in cursor.fetchmany(MAX_ROWS)]
    except (sqlite3.Error, sqlite3.Warning) as error:
        raise UnsafeSQL(str(error)) from error
    finally:
        db.close()


def parse_reply(reply):
    """Models often wrap JSON in extra text, so pull out the object."""
    match = re.search(r"\{.*\}", reply, re.DOTALL)
    if not match:
        raise ValueError("The model did not reply with JSON")
    return json.loads(match.group(0))


def answer(question, llm, db_path=None):
    """Full agent loop. One retry if the first query fails."""
    prompt, sql = question, None
    for _ in range(2):
        try:
            reply = parse_reply(llm(SQL_PROMPT, prompt))
            sql = reply.get("sql")
            if not sql:
                return {"status": "refused", "sql": None,
                        "answer": reply.get("reason") or "The data cannot answer that."}
            columns, rows = run_select(sql, db_path=db_path)
            break
        except (UnsafeSQL, ValueError) as error:
            prompt = f"{question}\n\nYour last query failed: {error}. Try again."
    else:
        return {"status": "error", "sql": sql,
                "answer": "I could not build a safe query for that question."}
    if rows:
        text = llm(EXPLAIN_PROMPT, f"Question: {question}\nColumns: {columns}\n"
                                   f"Rows: {rows[:20]}").strip()
    else:
        text = "The query ran but found no matching records."
    return {"status": "answered", "answer": text, "sql": sql,
            "columns": columns, "rows": rows}
