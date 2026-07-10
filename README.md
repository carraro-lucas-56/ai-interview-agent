# Candidate Screening System

A learning project for practicing **LangChain** and **LangGraph**. It's modeled
after an "Intelligent Hiring & Candidate Screening System" concept, but the
goal here is deliberate practice with agent/graph patterns, not a production
product — there is no UI.

## Current scope

Only the **Resume Parser & Scorer** is implemented: an agent that reads a
resume and a job description (PDF or text/Markdown), extracts structured data
from both, and produces a fit score with justification via a multi-node
LangGraph graph.

Other components from the original idea are stubbed out as placeholder
packages under `hiring_system/` (`screening_interview`, `skills_assessment`,
`bias_detection`, `candidate_ranking`) so they can be built later without a
restructure.

## Setup

```bash
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
cp .env.example .env  # then fill in OPENAI_API_KEY
```

## Usage

```bash
python main.py score \
  --resume data/samples/resumes/sample_resume.md \
  --jd data/samples/job_descriptions/sample_jd.md
```

## Tests

```bash
pytest
```

## Architecture

See `hiring_system/resume_scorer/graph.py` for the LangGraph wiring. Summary:

```
load_documents --(ok)--> extract_resume --> extract_job_requirements --> validate_extraction
load_documents --(fail)-> handle_failure --> END

validate_extraction --(retry_resume)--> extract_resume
validate_extraction --(retry_jd)------> extract_job_requirements
validate_extraction --(proceed)-------> score_candidate --> generate_justification --> finalize_output --> END
validate_extraction --(fail)----------> handle_failure --> END
```

State, Pydantic schemas: `hiring_system/resume_scorer/schemas.py`
Prompts: `hiring_system/resume_scorer/prompts.py`
Node implementations: `hiring_system/resume_scorer/nodes.py`

## Roadmap / future LangGraph practice

- Fan-out/fan-in parallel extraction of resume + JD using `Annotated` reducers
- `MemorySaver` checkpointer for state persistence across runs
- `.stream()` instead of `.invoke()` to observe node-by-node execution
- Sibling subgraphs: screening interview, skills assessment, bias detection, candidate ranking
