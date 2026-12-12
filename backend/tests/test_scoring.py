from rag.matcher import MatchResult, _compute_fit_score


def m(category, level):
    return MatchResult(requirement="x", category=category, match_level=level, reasoning="test")


def test_known_answer_from_smoke_test():
    # 4 strong must-haves, 2 none must-haves, 1 strong nice-to-have:
    # earned = 4*2 + 0 + 1 = 9, possible = 6*2 + 1 = 13, 9/13 = 69.2
    matches = [m("must_have", "strong")] * 4 + [m("must_have", "none")] * 2 + [m("nice_to_have", "strong")]
    assert _compute_fit_score(matches) == 69.2


def test_all_strong_is_100():
    assert _compute_fit_score([m("must_have", "strong"), m("nice_to_have", "strong")]) == 100.0


def test_all_none_is_0():
    assert _compute_fit_score([m("must_have", "none"), m("nice_to_have", "none")]) == 0.0


def test_empty_list_is_0():
    assert _compute_fit_score([]) == 0.0


def test_partial_counts_half():
    # (0.5*2 + 1*2) / 4 = 0.75
    assert _compute_fit_score([m("must_have", "partial"), m("must_have", "strong")]) == 75.0


def test_must_have_counts_double():
    must_only = _compute_fit_score([m("must_have", "strong"), m("nice_to_have", "none")])   # 2/3
    nice_only = _compute_fit_score([m("must_have", "none"), m("nice_to_have", "strong")])   # 1/3
    assert must_only == 66.7
    assert nice_only == 33.3
