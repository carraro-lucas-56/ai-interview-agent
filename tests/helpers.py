"""Shared test helpers: a scripted fake LLM and a driver that runs a whole interview."""
import itertools
from dataclasses import dataclass, field
from typing import Callable

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import RunnableLambda
from pydantic import Field


class ScriptedChatModel(BaseChatModel):
    """Fake chat model with scripted replies.

    `responses` is either a list of replies (used in order) or a function that receives the
    prompt messages and returns the reply. Every prompt is recorded in `calls`.

    LangChain's built-in fake models don't support `with_structured_output`, which the
    evaluator chain needs, so it is implemented here: it returns `schema(score, feedback)`
    and records the evaluator prompt in `eval_calls`.
    """

    responses: list[str] | Callable[[list[BaseMessage]], str] = Field(default_factory=list)
    score: int = 5
    feedback: str = "Scripted feedback."
    calls: list = Field(default_factory=list)
    eval_calls: list = Field(default_factory=list)

    @property
    def _llm_type(self) -> str:
        return "scripted-fake"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        self.calls.append(messages)
        if callable(self.responses):
            text = self.responses(messages)
        else:
            index = len(self.calls) - 1
            if index >= len(self.responses):
                raise AssertionError(f"ScriptedChatModel ran out of responses (call #{index + 1})")
            text = self.responses[index]
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=text))])

    def with_structured_output(self, schema, **kwargs):
        def _evaluate(prompt_value):
            self.eval_calls.append(prompt_value)
            return schema(score=self.score, feedback=self.feedback)

        return RunnableLambda(_evaluate)

    def last_prompt_text(self) -> str:
        return "\n".join(str(m.content) for m in self.calls[-1])


def always_vazio(_messages) -> str:
    return "VAZIO"


def always_ask() -> Callable[[list[BaseMessage]], str]:
    """A model that always asks a new, unique follow-up question."""
    counter = itertools.count(1)
    return lambda _messages: f"Scripted follow-up question #{next(counter)}?"


def get_state(agent, thread_id: str) -> dict:
    return agent.graph.get_state({"configurable": {"thread_id": thread_id}}).values


@dataclass
class Turn:
    is_base: bool
    base_index: int
    question: str
    answer: str


@dataclass
class Transcript:
    turns: list[Turn] = field(default_factory=list)
    final_state: dict = field(default_factory=dict)

    @property
    def evaluation(self):
        return self.final_state.get("evaluation")

    def followups_per_base(self, num_questions: int) -> dict[int, int]:
        counts = {i: 0 for i in range(num_questions)}
        for t in self.turns:
            if not t.is_base:
                counts[t.base_index] += 1
        return counts

    def followups_for(self, base_index: int) -> list[str]:
        return [t.question for t in self.turns if not t.is_base and t.base_index == base_index]

    def render(self) -> str:
        lines = []
        for n, t in enumerate(self.turns, 1):
            label = f"BASE Q{t.base_index + 1}" if t.is_base else f"FOLLOW-UP (on Q{t.base_index + 1})"
            lines += [f"--- Turn {n} | {label}", f"[INTERVIEWER] {t.question}", f"[CANDIDATE] {t.answer!r}"]
        ev = self.evaluation
        if ev is not None:
            lines += [f"EVALUATION score={ev.score}", f"FEEDBACK: {ev.feedback}"]
        return "\n".join(lines)


AnswerFn = Callable[[str, bool, int], str]  # (question, is_base, base_index) -> answer


def run_interview(agent, thread_id: str, questions: list[str], answer_fn: AnswerFn,
                  max_turns: int = 40) -> Transcript:
    """Drive a whole interview through the public API.

    The current question and the end of the interview are read from the graph state, so this
    helper doesn't depend on what start_interview / answer_user return.
    """
    transcript = Transcript()
    agent.start_interview(thread_id, questions)
    base_index = -1

    for _ in range(max_turns):
        state = get_state(agent, thread_id)
        if state.get("evaluation") is not None:
            transcript.final_state = state
            return transcript

        question = state["current_question"]
        is_base = question in questions
        if is_base:
            base_index = questions.index(question)
        answer = answer_fn(question, is_base, base_index)
        transcript.turns.append(Turn(is_base, base_index, question, answer))
        agent.answer_user(thread_id, answer)

    transcript.final_state = get_state(agent, thread_id)
    raise AssertionError(f"Interview did not finish within {max_turns} turns:\n{transcript.render()}")
