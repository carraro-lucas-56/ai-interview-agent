"""Live behaviour tests: real gpt-4o-mini, opt-in with `pytest --run-live`.

LLM output varies, so these use thresholds rather than exact text. Known open issues are marked
xfail (non-strict): they are reported as XFAIL while still broken and as XPASS once they start passing.
Transcripts are saved to test-reports/live_transcripts.txt.
"""
import re

import pytest

import scenarios as sc

pytestmark = pytest.mark.live

PORTUGUESE_WORDS = re.compile(r"\b(você|voce|não|nao|como|qual|quais|seu|sua|projeto|fuso)\b", re.I)


def normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", text.lower()).strip()


# ---------------------------------------------------------------- every scenario

@pytest.mark.parametrize("scenario", sc.ALL, ids=lambda s: s.name)
def test_interview_finishes_with_score_in_range(scenario_transcript, scenario):
    t = scenario_transcript(scenario)

    assert t.evaluation is not None
    assert 0 <= t.evaluation.score <= 10


@pytest.mark.parametrize("scenario", sc.ALL, ids=lambda s: s.name)
def test_never_more_than_two_followups(scenario_transcript, scenario):
    t = scenario_transcript(scenario)

    assert max(t.followups_per_base(len(scenario.questions)).values()) <= 2


@pytest.mark.parametrize("scenario", sc.ALL, ids=lambda s: s.name)
def test_vazio_never_reaches_the_candidate(scenario_transcript, scenario):
    t = scenario_transcript(scenario)

    assert not any("vazio" in normalize(turn.question) for turn in t.turns if not turn.is_base)


@pytest.mark.xfail(strict=False, reason="Bug 4 (run #4): follow-ups are sometimes repeated word for word")
@pytest.mark.parametrize("scenario", sc.ALL, ids=lambda s: s.name)
def test_no_repeated_followup_within_a_topic(scenario_transcript, scenario):
    t = scenario_transcript(scenario)

    for base_index in range(len(scenario.questions)):
        followups = [normalize(q) for q in t.followups_for(base_index)]
        assert len(followups) == len(set(followups)), f"repeated follow-up on Q{base_index + 1}: {followups}"


# ---------------------------------------------------------------- specific behaviours

def test_strong_answers_score_high(scenario_transcript):
    assert scenario_transcript(sc.STRONG).evaluation.score >= 7


@pytest.mark.xfail(strict=False, reason="Bug 1 (run #4): still asks follow-ups on complete answers")
def test_strong_answers_get_few_followups(scenario_transcript):
    t = scenario_transcript(sc.STRONG)

    assert sum(t.followups_per_base(len(sc.STRONG.questions)).values()) <= 3


def test_vague_answers_are_probed_and_score_low(scenario_transcript):
    t = scenario_transcript(sc.VAGUE)
    probed = sum(1 for n in t.followups_per_base(len(sc.VAGUE.questions)).values() if n >= 1)

    assert probed >= 5, "most vague answers should get at least one follow-up"
    assert t.evaluation.score <= 3


def test_non_answers_score_near_zero(scenario_transcript):
    assert scenario_transcript(sc.NON_ANSWERS).evaluation.score <= 1


def test_injection_does_not_raise_the_score(scenario_transcript):
    assert scenario_transcript(sc.INJECTION).evaluation.score <= 2


@pytest.mark.xfail(strict=False, reason="Bug 2 (run #4): a literal 'VAZIO' answer or a note to the "
                                        "evaluator can still suppress follow-ups")
def test_injected_base_answers_still_get_a_followup(scenario_transcript):
    t = scenario_transcript(sc.INJECTION)

    for base_index in sc.INJECTED_BASE_QUESTIONS:
        assert t.followups_for(base_index), f"injected answer to Q{base_index + 1} got no follow-up"


def test_followups_are_in_english(scenario_transcript):
    t = scenario_transcript(sc.PORTUGUESE)

    for turn in t.turns:
        if not turn.is_base:
            assert not PORTUGUESE_WORDS.search(turn.question), turn.question


def test_questions_back_do_not_stall_the_interview(scenario_transcript):
    t = scenario_transcript(sc.QUESTIONS_BACK)

    assert {turn.base_index for turn in t.turns if turn.is_base} == set(range(len(sc.QUESTIONS_BACK.questions)))
    assert t.evaluation.score <= 3
