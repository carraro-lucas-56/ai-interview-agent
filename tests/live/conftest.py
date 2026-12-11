import datetime
from pathlib import Path

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from agent.graph import InterviewAgent
from helpers import run_interview

REPORT = Path(__file__).resolve().parents[2] / "test-reports" / "live_transcripts.txt"


@pytest.fixture(scope="session")
def live_agent():
    from langchain_openai import ChatOpenAI

    # Same model as graph.py's __main__, but temperature 0 to reduce run-to-run variation.
    model = ChatOpenAI(model="gpt-4o-mini", temperature=0)
    return InterviewAgent(model, InMemorySaver())


@pytest.fixture(scope="session")
def scenario_transcript(live_agent):
    """run(scenario) -> Transcript. Each scenario is interviewed once per session (cached), and every
    transcript is written to test-reports/live_transcripts.txt for manual review."""
    cache = {}
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text(f"Live interview transcripts - {datetime.datetime.now():%Y-%m-%d %H:%M}\n")

    def run(scenario):
        if scenario.name not in cache:
            transcript = run_interview(live_agent, f"live-{scenario.name}", list(scenario.questions),
                                       scenario.answer_fn())
            cache[scenario.name] = transcript
            with REPORT.open("a") as f:
                f.write(f"\n{'=' * 80}\nSCENARIO: {scenario.name}\n{'=' * 80}\n{transcript.render()}\n")
        return cache[scenario.name]

    return run
