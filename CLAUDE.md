# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

An AI mock-interview agent (LangGraph + langchain-openai, `gpt-4o-mini`). It asks a list of base questions, lets the LLM ask up to 2 follow-ups per base question, then returns a structured `Evaluation(score 0–10, feedback)`. It is being turned into a multi-service system (planned: Next.js frontend, main FastAPI API, this agent service, Postgres) — see README "Where it's going". Only the agent service exists today.

## Commands

```bash
# Setup (tests only need requirements-dev.txt; the service needs agents/interview_agent/requirements.txt)
python -m venv .venv && source .venv/bin/activate
pip install -r agents/interview_agent/requirements.txt -r requirements-dev.txt
cp .env.example .env   # set OPENAI_API_KEY

# Tests (run from repo root; pytest.ini puts agents/interview_agent and tests on sys.path)
pytest                                        # offline, deterministic, no API calls
pytest tests/test_graph_flow.py::test_name    # single test
pytest --run-live -m live -v                  # real gpt-4o-mini, costs money; transcripts -> test-reports/live_transcripts.txt

# Run the agent
cd agents/interview_agent && python -m agent.graph     # interactive terminal interview
docker compose up --build                              # FastAPI service on :8000 (uvicorn --reload, source mounted)
```

No linter is configured yet.

## Architecture

The agent is imported as the top-level package `agent` (e.g. `from agent.prompts import ...`), so `agents/interview_agent/` must be on the path — this is why `pytest.ini` sets `pythonpath` and why the terminal entry point must be run from that directory.

- `agent/graph.py` — `InterviewAgent(model, checkpointer)`. The model is injected (swappable for Ollama or the test fake).
- `agent/models.py` — `State`, `InterviewTurn`, `Evaluation`.
- `agent/prompts.py` — follow-up and evaluator prompts (also unused resume/HR prompts).
- `agent/utils.py` — default `INTERVIEW_QUESTIONS`, plus a PDF/OCR `load()` (pypdf + tesseract) for resumes in `data/`; it is imported by `graph.py`, which is why the tests need pypdf/pillow/pytesseract.
- `main.py` — FastAPI app: `POST /interviews` (body: list of questions → `thread_id`, first question) and `POST /interviews/{thread_id}/answers`. Uses a module-level `InMemorySaver`, so state is lost on restart. Work in progress.

**Turn-based graph:** each call to `start_interview` / `answer_user` is one graph invocation that runs until there is a question to ask (or an evaluation) and then hits `END`. State persists between turns via the checkpointer keyed by `thread_id`; the graph never blocks for input. Flow: `entry_node` (appends the last Q/A to `conversation_history`) → routes to `call_model` (if fewer than 2 follow-ups so far), `select_question` (next base question, resets the counter) or `evaluate_interview` (structured output via `model.with_structured_output(Evaluation)`).

**Contracts that span files (tests enforce them):**
- The follow-up model replies either with a question or the exact sentinel `VAZIO`; `graph.py` checks `.strip() == "VAZIO"`.
- Both prompt templates must have `{conversation_history}` as their **only** input variable, wrapped once in `<transcript>…</transcript>`. Any other `{...}` in a prompt breaks at runtime — escape literal braces as `{{ }}`.
- Prompts treat candidate answers as data (prompt-injection hardening); `answer_user` rejects answers containing `</transcript>`, blank answers, unknown threads and finished interviews.

## Tests

- `tests/helpers.py` — `ScriptedChatModel`, a fake `BaseChatModel` with scripted replies (list or callable) that records prompts in `calls` / `eval_calls` and implements `with_structured_output`. `run_interview()` drives a full interview through the public API, reading progress from graph state. Use the `make_agent(responses, score=...)` fixture from `tests/conftest.py`.
- `tests/live/` — scenario-based tests against the real model (temperature 0), asserting thresholds rather than exact text. Skipped unless `--run-live` and `OPENAI_API_KEY` are set.
- Conventions: each test's docstring names the bug/run it guards against. Known open issues are marked `xfail` with a reason (`strict=True` offline, `strict=False` live) rather than removed.

## History

The agent's graph/state/routing were written by hand by the author as LangGraph practice; Claude's past role was reviewer/tester (running mock interviews, rewriting prompts, writing the test suite). Ask before restructuring the graph logic itself.
