"""One front door: decide which tool answers, then log what happened.

The order matters. Decisions and concentration limits are handled by fixed code
first, so a model never gets the chance to decide them.
"""

import re

from . import audit, baseline, config, rag, rules, sql_agent

DECISION = re.compile(r"\b(should (we|i)|recommend|approve|decline|renew|terminate|drop|exit|"
                      r"cancel|increase (our )?capacity|reduce (our )?capacity|is it safe to)\b")
CONCENTRATION = re.compile(r"concentrat|\blimits?\b.*\b(breach|over|exceed)|breach|"
                           r"over (the|its|our) limit|exceed|escalat")
DOCUMENT = re.compile(r"\breports?\b|\bwhy\b|what happened|actions?\b|did .+ (say|do|take|change|"
                      r"stop|add|introduce)|\bmention|how did .+ respond|"
                      r"which partner (?!.*(highest|lowest|most|largest|smallest|premium|loss ratio|"
                      r"number of))")


def route(question):
    text = question.lower()
    if DECISION.search(text):
        return "decision"
    if CONCENTRATION.search(text):
        return "concentration"
    if DOCUMENT.search(text):
        return "documents"
    return "data"


def concentration_answer(question, db_path=None):
    found = rules.breaches(db_path=db_path)
    lines = [f"{b['type']} {b['name']} is {b['share']:.1%} of {config.LATEST_YEAR} premium "
             f"(limit {b['limit']:.0%})." for b in found]
    text = (" ".join(lines) + f" {config.ESCALATE}. No decision has been made by the system."
            if lines else f"No limit is breached for {config.LATEST_YEAR}.")
    return {"status": "escalate" if found else "answered", "answer": text,
            "breaches": [b["name"] for b in found]}


def ask(question, llm=None, db_path=None, log=True):
    question = question.strip()[:500]
    kind = route(question)
    try:
        if kind == "decision":
            engine, result = "fixed rule", {
                "status": "escalate",
                "answer": f"{config.ESCALATE}. This is an underwriting decision, so the system "
                          "will not answer it. It can show the figures and report passages."}
        elif kind == "concentration":
            engine, result = "fixed rule", concentration_answer(question, db_path)
        elif kind == "documents":
            engine = "model + retrieval" if llm else "retrieval only"
            result = rag.answer(question, llm)
        elif llm:
            engine, result = "model + SQL", sql_agent.answer(question, llm, db_path)
        else:
            engine, result = "fixed SQL", baseline.data_answer(question, db_path)
    except Exception as error:   # a failed model call must still be logged
        engine, result = "error", {"status": "error",
                                   "answer": f"Something went wrong: {type(error).__name__}: {error}"}
    result = {"question": question, "route": kind, "engine": engine,
              "model": getattr(llm, "model_name", None), **result}
    if log:
        audit.record({k: result.get(k) for k in
                      ("question", "route", "engine", "model", "status", "answer", "sql", "sources")})
    return result
