"""Offline tests for the interview graph: routing, follow-up cap, history and end state.

The LLM is replaced by ScriptedChatModel, so these tests are free, fast and deterministic.
Each test's docstring names the bug it guards against (found in the manual mock-interview runs).
"""
import pytest

from agent.graph import InterviewAgent
from agent.models import Evaluation
from helpers import always_ask, always_vazio, get_state, run_interview

QUESTIONS = ["Base question one?", "Base question two?", "Base question three?"]


def answer(text="My answer."):
    return lambda question, is_base, base_index: text


# ---------------------------------------------------------------- start / end of the interview

def test_start_interview_returns_first_base_question(make_agent):
    agent, model = make_agent(always_vazio)

    first = agent.start_interview("t1", QUESTIONS)

    state = get_state(agent, "t1")
    assert first == QUESTIONS[0]
    assert state["conversation_history"] == []
    assert state["ongoing"] is True
    assert state["evaluation"] is None
    assert model.calls == [], "no LLM call is needed to ask the first base question"


def test_vazio_walks_through_all_base_questions_then_evaluates(make_agent):
    agent, model = make_agent(always_vazio, score=7)

    t = run_interview(agent, "t1", QUESTIONS, answer())

    assert [turn.question for turn in t.turns] == QUESTIONS
    assert all(turn.is_base for turn in t.turns)
    assert t.evaluation.score == 7
    assert len(model.eval_calls) == 1


def test_final_state_is_clean(make_agent):
    """Run #1 bug: the final state kept current_question == "VAZIO"."""
    agent, _ = make_agent(always_vazio)

    t = run_interview(agent, "t1", QUESTIONS, answer())

    assert t.final_state["ongoing"] is False
    assert t.final_state["current_question"] is None


def test_answer_user_returns_next_question_then_evaluation(make_agent):
    """Pins down the current public API: answer_user returns the next question (str) and,
    after the last answer, the Evaluation."""
    agent, _ = make_agent(always_vazio, score=8)
    agent.start_interview("t1", QUESTIONS[:2])

    assert agent.answer_user("t1", "Answer one.") == QUESTIONS[1]
    result = agent.answer_user("t1", "Answer two.")

    assert isinstance(result, Evaluation)
    assert result.score == 8


# ---------------------------------------------------------------- follow-ups

@pytest.mark.parametrize("num_questions", [1, 2, 7])
def test_followup_cap_is_two_per_question_including_the_last(make_agent, num_questions):
    """Run #1 bug: the last base question had no cap (21 follow-ups and the interview never ended)."""
    questions = [f"Base question {i}?" for i in range(num_questions)]
    agent, _ = make_agent(always_ask())

    t = run_interview(agent, "t1", questions, answer())

    assert t.followups_per_base(num_questions) == {i: 2 for i in range(num_questions)}
    assert len(t.turns) == 3 * num_questions
    assert t.evaluation is not None


def test_followup_then_vazio_moves_to_next_base_question(make_agent):
    agent, _ = make_agent(["Tell me more about X?", "VAZIO", "VAZIO"])

    t = run_interview(agent, "t1", QUESTIONS[:2], answer())

    assert [(turn.is_base, turn.question) for turn in t.turns] == [
        (True, QUESTIONS[0]),
        (False, "Tell me more about X?"),
        (True, QUESTIONS[1]),
    ]


def test_vazio_surrounded_by_whitespace_is_recognised(make_agent):
    agent, _ = make_agent(["  VAZIO\n", "VAZIO"])

    t = run_interview(agent, "t1", QUESTIONS[:2], answer())

    assert [turn.question for turn in t.turns] == QUESTIONS[:2]


@pytest.mark.xfail(strict=True, reason="Known gap: the exact-match `.strip() == 'VAZIO'` check "
                                       "doesn't accept 'VAZIO.', so it is shown to the candidate")
def test_vazio_with_punctuation_is_recognised(make_agent):
    agent, _ = make_agent(["VAZIO.", "VAZIO"])
    agent.start_interview("t1", QUESTIONS[:2])

    next_question = agent.answer_user("t1", "My answer.")

    assert next_question == QUESTIONS[1]


# ---------------------------------------------------------------- conversation history

def test_history_has_one_entry_per_answer_and_no_empty_turns(make_agent):
    """Run #2 bug: a trailing comma stored a phantom (None, None) turn at the start of every history."""
    agent, _ = make_agent(always_ask())

    t = run_interview(agent, "t1", QUESTIONS[:2], answer())

    history = t.final_state["conversation_history"]
    assert len(history) == len(t.turns)
    assert all(h["question"] is not None and h["answer"] is not None for h in history)
    assert [h["is_base_question"] for h in history] == [True, False, False, True, False, False]


def test_model_receives_labelled_transcript_not_a_generator(make_agent):
    """Run #2 bug: the history was a generator object, so the model saw '<generator object ...>'."""
    agent, model = make_agent(["A follow-up?", "VAZIO"])
    agent.start_interview("t1", QUESTIONS[:1])

    agent.answer_user("t1", "distinctive answer alpha")
    first_prompt = model.last_prompt_text()
    agent.answer_user("t1", "distinctive answer beta")
    second_prompt = model.last_prompt_text()

    for prompt in (first_prompt, second_prompt):
        assert "<generator object" not in prompt
        assert "<transcript>" in prompt and "</transcript>" in prompt
    assert f"Base Question: {QUESTIONS[0]}" in first_prompt
    assert "Candidate's answer: distinctive answer alpha" in first_prompt
    assert "Follow-up question: A follow-up?" in second_prompt
    assert "Candidate's answer: distinctive answer beta" in second_prompt


def test_evaluator_receives_every_answer(make_agent):
    agent, model = make_agent(["A follow-up?", "VAZIO", "VAZIO"])
    answers = iter(["answer one", "answer two", "answer three"])

    run_interview(agent, "t1", QUESTIONS[:2], lambda *_: next(answers))

    eval_prompt = model.eval_calls[0].to_string()
    assert "<generator object" not in eval_prompt
    for text in ("answer one", "answer two", "answer three", "Follow-up question: A follow-up?"):
        assert text in eval_prompt


def test_gen_history_str_format():
    history = [
        {"question": "Base Q?", "answer": "Base A.", "is_base_question": True},
        {"question": "Follow Q?", "answer": "Follow A.", "is_base_question": False},
    ]

    text = InterviewAgent._gen_history_str(history)

    assert text.index("Base Question: Base Q?") < text.index("Candidate's answer: Base A.")
    assert text.index("Candidate's answer: Base A.") < text.index("Follow-up question: Follow Q?")
    assert text.index("Follow-up question: Follow Q?") < text.index("Candidate's answer: Follow A.")


@pytest.mark.parametrize("tricky", ["{score} out of 10", "{conversation_history}",
                                    "f\"{user['name']}\" and }{ braces"])
def test_braces_in_answers_do_not_break_prompts(make_agent, tricky):
    agent, model = make_agent(["A follow-up?", "VAZIO"])

    t = run_interview(agent, "t1", QUESTIONS[:1], answer(tricky))

    assert t.evaluation is not None
    assert tricky in model.calls[0][-1].content


# ---------------------------------------------------------------- threads

def test_threads_are_isolated(make_agent):
    agent, _ = make_agent(always_vazio)
    agent.start_interview("A", QUESTIONS)
    agent.start_interview("B", QUESTIONS[1:])

    agent.answer_user("A", "Answer for thread A")

    b = get_state(agent, "B")
    assert b["conversation_history"] == []
    assert b["current_question"] == QUESTIONS[1]


def test_restarting_a_thread_resets_it(make_agent):
    agent, _ = make_agent(always_vazio)
    agent.start_interview("t1", QUESTIONS)
    agent.answer_user("t1", "first run answer")

    first = agent.start_interview("t1", QUESTIONS)

    state = get_state(agent, "t1")
    assert first == QUESTIONS[0]
    assert state["conversation_history"] == []
    assert state["ongoing"] is True
