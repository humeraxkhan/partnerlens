"""Guard the answer key: check some correct answers without using any SQL."""

import json

from partnerlens import build, config, evaluate, quality


def setup_module():
    build.main()


def load():
    return json.loads((config.ROOT / "eval" / "questions.json").read_text(encoding="utf-8"))


def test_between_40_and_50_questions():
    assert 40 <= len(load()) <= 50


def test_answer_key_matches_plain_python():
    partners = quality.read_csv(config.PARTNERS_CSV)
    rows, _ = quality.check_rows(quality.read_csv(config.RAW_CSV), partners)
    rates = {(r["year"], r["currency"]): float(r["usd_per_unit"])
             for r in quality.read_csv(config.FX_CSV)}

    def total(field, **where):
        return sum(float(r[field]) * rates[(r["quarter"][:4], r["currency"])] for r in rows
                   if all(r[k].startswith(v) for k, v in where.items()))

    key = {q["question"]: q["expected"] for q in load()}
    assert evaluate.close(total("gross_premium", quarter="2025"),
                          key["What was total premium in 2025?"][0][0])
    cyber = (total("claims_incurred", quarter="2025", line_of_business="Cyber")
             / total("gross_premium", quarter="2025", line_of_business="Cyber"))
    assert evaluate.close(cyber, key["What is the loss ratio for Cyber in 2025?"][0][0])
