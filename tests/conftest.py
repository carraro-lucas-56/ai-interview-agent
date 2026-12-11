from pathlib import Path

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from agent.graph import InterviewAgent
from helpers import ScriptedChatModel

ROOT = Path(__file__).resolve().parent.parent


def pytest_addoption(parser):
    parser.addoption("--run-live", action="store_true", default=False,
                     help="run tests marked 'live' against the real OpenAI model (costs money)")


def pytest_collection_modifyitems(config, items):
    if config.getoption("--run-live"):
        import os
        from dotenv import load_dotenv

        load_dotenv(ROOT / ".env")
        if os.getenv("OPENAI_API_KEY"):
            return
        reason = "OPENAI_API_KEY is not set (put it in .env)"
    else:
        reason = "live LLM test: pass --run-live to run it (uses the OpenAI API)"

    skip = pytest.mark.skip(reason=reason)
    for item in items:
        if "live" in item.keywords:
            item.add_marker(skip)


@pytest.fixture
def make_agent():
    """Factory: make_agent(responses, score=5) -> (agent, fake_model), with a fresh checkpointer."""

    def _make(responses, score: int = 5, feedback: str = "Scripted feedback."):
        model = ScriptedChatModel(responses=responses, score=score, feedback=feedback)
        return InterviewAgent(model, InMemorySaver()), model

    return _make
