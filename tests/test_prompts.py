"""Offline checks that the prompt templates stay compatible with graph.py."""
import pytest
from langchain_core.prompts import ChatPromptTemplate

from agent import prompts

PROMPT_PAIRS = {
    "follow-up": (prompts.CHATBOT_SYSTEM_PROMPT, prompts.CHATBOT_HUMAN_PROMPT),
    "evaluator": (prompts.INTERVIEW_EVALUATOR_SYSTEM_PROMPT, prompts.INTERVIEW_EVALUATOR_HUMAN_PROMPT),
}


def build(name) -> ChatPromptTemplate:
    system, human = PROMPT_PAIRS[name]
    return ChatPromptTemplate.from_messages([("system", system), ("human", human)])


@pytest.mark.parametrize("name", PROMPT_PAIRS)
def test_only_variable_is_conversation_history(name):
    """graph.py only passes conversation_history; any other {placeholder} would raise at runtime."""
    assert build(name).input_variables == ["conversation_history"]


@pytest.mark.parametrize("name", PROMPT_PAIRS)
def test_formats_with_brace_heavy_history(name):
    history = "Base Question: Q? \n\nCandidate's answer: {score} }{ {conversation_history}\n"

    messages = build(name).format_messages(conversation_history=history)

    assert history in messages[-1].content


@pytest.mark.parametrize("name", PROMPT_PAIRS)
def test_history_is_wrapped_in_transcript_tags(name):
    human = PROMPT_PAIRS[name][1]
    assert human.count("{conversation_history}") == 1
    assert human.index("<transcript>") < human.index("{conversation_history}") < human.index("</transcript>")


def test_followup_prompt_keeps_the_vazio_contract():
    """graph.py moves on only when the model replies exactly VAZIO."""
    assert "VAZIO" in prompts.CHATBOT_HUMAN_PROMPT
