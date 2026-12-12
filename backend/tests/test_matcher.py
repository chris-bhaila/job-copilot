import pytest

from rag import matcher
from rag.jd_parser import Requirement
from rag.matcher import LLMMatchJudgment


class FakeLLM:
    """Stands in for ChatGroq. with_structured_output returns a function that the
    prompt chain calls, and that function returns a fixed judgment. No network."""

    def __init__(self, judgment):
        self.judgment = judgment

    def with_structured_output(self, schema):
        return lambda _prompt_value: self.judgment


@pytest.fixture
def fake_retrieve(monkeypatch):
    chunk = {"metadata": {"name": "Some Project"}, "text": "Built a thing with Python."}
    monkeypatch.setattr(matcher, "retrieve", lambda query, top_k=3: [chunk])


def run_with(monkeypatch, judgment):
    monkeypatch.setattr(matcher, "_get_llm", lambda: FakeLLM(judgment))
    req = Requirement.model_construct(text="Docker knowledge", category="must_have", skill_area="devops")
    return matcher._match_single_requirement(req)


def test_none_never_keeps_a_bullet(monkeypatch, fake_retrieve):
    # Even if the LLM slips and returns a bullet with "none", the guardrail must drop it.
    judgment = LLMMatchJudgment(
        match_level="none", matched_evidence=None, drafted_bullet="Invented Docker experience", reasoning="no evidence"
    )
    result = run_with(monkeypatch, judgment)
    assert result.match_level == "none"
    assert result.drafted_bullet is None


def test_strong_keeps_its_bullet(monkeypatch, fake_retrieve):
    judgment = LLMMatchJudgment(
        match_level="strong", matched_evidence="Some Project", drafted_bullet="Built a thing with Python.", reasoning="stated"
    )
    result = run_with(monkeypatch, judgment)
    assert result.drafted_bullet == "Built a thing with Python."
    assert result.requirement == "Docker knowledge"
    assert result.category == "must_have"
