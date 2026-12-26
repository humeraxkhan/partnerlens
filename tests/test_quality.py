from partnerlens import config, generate, quality


def setup_module():
    generate.generate()


def test_every_planted_issue_is_found_and_nothing_else():
    planted = {(r["record_id"], r["issue"]) for r in quality.read_csv(config.PLANTED_CSV)}
    _, issues = quality.check_rows(quality.read_csv(config.RAW_CSV),
                                   quality.read_csv(config.PARTNERS_CSV))
    found = {(i["record_id"], i["issue"]) for i in issues}
    assert found == planted


def test_quarantined_rows_never_reach_the_clean_data():
    keep, issues = quality.check_rows(quality.read_csv(config.RAW_CSV),
                                      quality.read_csv(config.PARTNERS_CSV))
    bad = {i["record_id"] for i in issues if i["action"] == "quarantine"}
    assert bad and not bad & {r["record_id"] for r in keep}
    assert len({r["record_id"] for r in keep}) == len(keep)
