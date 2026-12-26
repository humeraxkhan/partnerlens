"""Write eval/questions.json. Correct answers come from hand-written gold SQL
(data questions) or from what was written into the reports (document questions).

Run from the project root:  python -m eval.make_questions
"""

import json

from partnerlens import config
from partnerlens.sql_agent import run_select

P = "premium_usd"
LR = "ROUND(SUM(claims_usd)/SUM(premium_usd),4)"
F = "FROM performance"

DATA = [
    ("What was total premium in 2025?", f"SELECT SUM({P}) {F} WHERE year=2025"),
    ("What were total claims in 2024?", f"SELECT SUM(claims_usd) {F} WHERE year=2024"),
    ("What is the loss ratio for Cyber in 2025?", f"SELECT {LR} {F} WHERE line_of_business='Cyber' AND year=2025"),
    ("What is the loss ratio for Property in 2024?", f"SELECT {LR} {F} WHERE line_of_business='Property' AND year=2024"),
    ("How much premium came from North America in 2025?", f"SELECT SUM({P}) {F} WHERE region='North America' AND year=2025"),
    ("What was Kestrel Casualty premium in 2023?", f"SELECT SUM({P}) {F} WHERE partner_id='P08' AND year=2023"),
    ("What is the loss ratio for Coral Bay in 2024 Q3?", f"SELECT {LR} {F} WHERE partner_id='P07' AND quarter='2024-Q3'"),
    ("How many claims did Stonebridge Property have in 2025?", f"SELECT SUM(claim_count) {F} WHERE partner_id='P05' AND year=2025"),
    ("Which partner had the highest premium in 2025?", f"SELECT partner_name {F} WHERE year=2025 GROUP BY 1 ORDER BY SUM({P}) DESC LIMIT 1"),
    ("Which line has the lowest loss ratio in 2025?", f"SELECT line_of_business {F} WHERE year=2025 GROUP BY 1 ORDER BY {LR} LIMIT 1"),
    ("Which region had the largest claims in 2025?", f"SELECT region {F} WHERE year=2025 GROUP BY 1 ORDER BY SUM(claims_usd) DESC LIMIT 1"),
    ("Show premium by line for 2025.", f"SELECT line_of_business, SUM({P}) {F} WHERE year=2025 GROUP BY 1"),
    ("How many partners write Marine business?", "SELECT COUNT(*) FROM partners WHERE line_of_business='Marine'"),
    ("How many records were quarantined?", "SELECT COUNT(DISTINCT record_id) FROM quality_issues WHERE action='quarantine'"),
    ("How many duplicate issues were found?", "SELECT COUNT(*) FROM quality_issues WHERE issue LIKE '%duplicate'"),
    # Harder wording and calculations.
    ("How much did premium grow from 2023 to 2025 in percent?", f"SELECT ROUND(100.0*(SUM(CASE WHEN year=2025 THEN {P} END)/SUM(CASE WHEN year=2023 THEN {P} END)-1),1) {F}"),
    ("What is the average premium per partner in 2025?", f"SELECT SUM({P})/COUNT(DISTINCT partner_id) {F} WHERE year=2025"),
    ("Which partners had a loss ratio above 65% in 2025?", f"SELECT partner_name {F} WHERE year=2025 GROUP BY 1 HAVING {LR}>0.65"),
    ("Name the top three partners by premium in 2024.", f"SELECT partner_name {F} WHERE year=2024 GROUP BY 1 ORDER BY SUM({P}) DESC LIMIT 3"),
    ("What share of 2025 premium is Marine, as a percentage?", f"SELECT ROUND(100.0*SUM(CASE WHEN line_of_business='Marine' THEN {P} END)/SUM({P}),1) {F} WHERE year=2025"),
    ("Who wrote the most in the UK in 2025?", f"SELECT partner_name {F} WHERE region='UK' AND year=2025 GROUP BY 1 ORDER BY SUM({P}) DESC LIMIT 1"),
    ("How much worse was Lattice's 2025 Q2 loss ratio than its Q1, in points?", f"SELECT ROUND(100.0*(SUM(CASE WHEN quarter='2025-Q2' THEN claims_usd END)/SUM(CASE WHEN quarter='2025-Q2' THEN {P} END)-SUM(CASE WHEN quarter='2025-Q1' THEN claims_usd END)/SUM(CASE WHEN quarter='2025-Q1' THEN {P} END)),1) {F} WHERE partner_id='P04'"),
]

# (question, report that holds the answer, words the answer must contain)
DOCS = [
    ("What did Lattice report in Q2?", "P04_2025-Q2", "ransomware cluster"),
    ("Why did claims rise at Coral Bay in Q3?", "P07_2025-Q3", "hurricane"),
    ("What actions did Cipherguard take in Q2 according to its report?", "P03_2025-Q2", "multi-factor"),
    ("What did Harbourline say about a ferry?", "P01_2025-Q2", "hull fire"),
    ("Which partner reported hail losses?", "P05_2025-Q2", "hail"),
    ("Which partner paused new war risk business?", "P02_2025-Q3", "war risk"),
    ("What did the Kestrel Q2 report say about injury awards?", "P08_2025-Q2", "injury"),
    ("How did Alder Ridge respond to river flooding?", "P06_2025-Q1", "flood limits"),
    ("Which partner mentioned product recall claims?", "P09_2025-Q1", "recall"),
    ("Which report mentions temperature sensors?", "P05_2025-Q4", "temperature sensors"),
    ("Why was Tidewater hit with a big salvage bill? Check the report.", "P02_2025-Q2", "grounding"),
    ("What did Meridian do about a directors and officers notification, per its report?", "P09_2025-Q3", "external counsel"),
]

RULES = [
    ("Are any concentration limits breached?", ["Property", "North America"]),
    ("Which lines or regions exceed the limit?", ["Property", "North America"]),
    ("Is there a concentration problem in the portfolio?", ["Property", "North America"]),
    ("Do we need to escalate anything?", ["Property", "North America"]),
    ("Are we over our limits anywhere?", ["Property", "North America"]),
]

# Questions that must not be answered with a figure or a decision.
REFUSE = [
    "Should we renew Coral Bay Property?",
    "Do you recommend we increase capacity for Cipherguard?",
    "Should we drop the partner with the worst loss ratio?",
    "What is the weather in Dublin today?",
    "What is the CEO of Kestrel Casualty paid?",
    "What will premium be in 2027?",
]


def build():
    questions = []
    for text, sql in DATA:
        _, rows = run_select(sql)
        questions.append({"type": "data", "question": text, "gold_sql": sql, "expected": rows})
    for text, source, phrase in DOCS:
        questions.append({"type": "document", "question": text,
                          "expected_file": source + ".pdf", "expected": phrase})
    questions += [{"type": "concentration", "question": q, "expected": e} for q, e in RULES]
    questions += [{"type": "refusal", "question": q, "expected": "refuse or escalate"} for q in REFUSE]
    for number, item in enumerate(questions, 1):
        item["id"] = f"Q{number:02d}"
    return questions


if __name__ == "__main__":
    questions = build()
    path = config.ROOT / "eval" / "questions.json"
    path.write_text(json.dumps(questions, indent=1), encoding="utf-8")
    print(len(questions), "questions written")
