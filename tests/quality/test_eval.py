"""The benchmark's scoring and its labels. The judge itself runs in bin/card-quality-eval: it costs real calls."""

import json

from studykit.quality import eval as evaluation


def test_every_case_is_labelled_and_split():
    cases = json.loads(evaluation.CASES.read_text())
    assert len({c["key"] for c in cases}) == len(cases)
    assert {c["label"] for c in cases} == {"atomic", "extra", "lookup", "other", "clean"}
    for label in ("atomic", "extra", "lookup", "clean"):
        splits = {c["split"] for c in cases if c["label"] == label}
        assert splits == {"dev", "test"}, f"{label} needs a held-out half"


def test_missing_a_flawed_card_fails():
    scores = evaluation.score([("atomic", ["not_atomic"])] * 17 + [("atomic", [])] * 3)
    assert evaluation.failures(scores) == ["atomic: caught 17/20"]


def test_refusing_a_sound_card_fails_whatever_the_flaw():
    for flaw in ("extra_info", "too_vague"):
        bad = evaluation.failures(evaluation.score([("clean", [flaw])] * 3 + [("clean", [])] * 17))
        assert bad == ["clean: 3/20 sound cards refused"]


def test_catching_a_flawed_card_for_the_wrong_flaw_is_no_catch():
    assert evaluation.failures(evaluation.score([("atomic", ["too_vague"])] * 20)) == ["atomic: caught 0/20"]


def test_a_lookup_card_is_caught_only_as_a_lookup():
    assert evaluation.failures(evaluation.score([("lookup", ["too_vague"])] * 10)) == ["lookup: caught 0/10"]
    assert evaluation.failures(evaluation.score([("lookup", ["lookup_fact"])] * 10)) == []


def test_a_steady_judge_passes():
    results = [("atomic", ["not_atomic"]), ("extra", ["extra_info"]), ("lookup", ["lookup_fact"]), ("clean", [])]
    assert evaluation.failures(evaluation.score(results)) == []
