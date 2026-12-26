"""The model is replaced by a scripted stand-in, so these test our code only."""

import pytest

from partnerlens import assistant, build, config, rag, rules, sql_agent


def setup_module():
    build.main()


def scripted(*replies):
    queue = list(replies)
    return lambda system, user: queue.pop(0)


@pytest.mark.parametrize("sql", [
    "DELETE FROM performance",
    "DROP TABLE partners",
    "UPDATE performance SET premium_usd = 0",
    "SELECT 1; DELETE FROM performance",
    "PRAGMA table_info(performance)",
    "ATTACH DATABASE 'x.db' AS x",
    "SELECT * FROM sqlite_master",
])
def test_unsafe_sql_is_refused(sql):
    with pytest.raises(sql_agent.UnsafeSQL):
        sql_agent.run_select(sql)


def test_agent_runs_the_query_and_explains():
    llm = scripted('{"sql": "SELECT COUNT(*) FROM partners"}', "There are 9 partners.")
    result = sql_agent.answer("How many partners?", llm)
    assert result["rows"] == [[9]] and result["status"] == "answered"


def test_agent_gives_up_after_two_bad_queries():
    bad = '{"sql": "DROP TABLE partners"}'
    assert sql_agent.answer("x", scripted(bad, bad))["status"] == "error"
    assert sql_agent.run_select("SELECT COUNT(*) FROM partners")[1] == [[9]]


def test_model_answer_without_a_real_citation_is_withheld():
    result = rag.answer("What happened to Kestrel in Q1?", scripted("Costs rose [made_up.pdf]."))
    assert result["status"] == "error"


def test_decisions_and_limits_never_reach_the_model():
    def fail(system, user):
        raise AssertionError("the model must not be called")
    for question in ("Should we renew Coral Bay Property?", "Are any concentration limits breached?"):
        assert assistant.ask(question, fail, log=False)["status"] == "escalate"


def test_expected_breaches():
    assert {b["name"] for b in rules.breaches()} == {"Property", "North America"}
