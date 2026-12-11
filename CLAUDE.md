# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project state

Job Copilot: paste a job description, get a per-requirement match report against Chris Bhaila's resume, a weighted fit score, and drafted resume bullets. Only the `backend/rag/` pipeline is implemented. These files are currently **empty placeholders**: `README.md`, `backend/app/main.py`, `backend/app/schemas.py`, `backend/app/routes/analyze.py`, `backend/eval/run_eval.py`, `backend/eval/test_jds.jsonl`, and all of `frontend/`. There is no test suite yet (pytest is in requirements but no tests exist), and no linter or build config.

## Commands

Run everything from `backend/` (imports are `app.*` and `rag.*`, relative to that directory).

```bash
pip install -r requirements.txt          # uses the CPU-only PyTorch index
python check_matcher.py                  # end-to-end smoke test on a sample JD (calls Groq)
python check_jd_parser.py                # JD parsing only
uvicorn app.main:app --reload            # once main.py is implemented
```

Config: `GROQ_API_KEY` (required; `app/config.py` raises at import if missing) and optional `GROQ_MODEL` (default `openai/gpt-oss-120b`). `load_dotenv(override=True)` means a `.env` value overrides the shell environment. `.env.example` is at the repo root and `config.py`'s error message says `backend/.env`; `load_dotenv` finds the file by searching upward from the calling file, so either location is picked up.

## Architecture

Pipeline in `backend/rag/matcher.py::analyze_job_fit`:

1. `jd_parser.parse_job_description` uses the LLM to extract `role_title`, `seniority_level`, and a list of `Requirement(text, category)`, where category is `must_have` or `nice_to_have`.
2. For each requirement, independently: `vectorstore.retrieve(requirement.text, top_k=3)` returns resume chunks from Chroma. The LLM judges the match using **only** those chunks (not the full resume), via `with_structured_output(LLMMatchJudgment)`.
3. `_compute_fit_score`: strong=1.0, partial=0.5, none=0.0, weighted must_have=2x and nice_to_have=1x, scaled to 0-100.

Key design points:
- **Grounding is the core invariant.** `rag/resume_data.py` (SKILLS, EXPERIENCE, PROJECTS, EDUCATION) is the single source of truth; drafted bullets must be traceable to retrieved entries. `MATCH_SYSTEM_PROMPT` lives in `rag/prompts.py`. `matcher.py` also forces `drafted_bullet=None` when `match_level == "none"`.
- `LLMMatchJudgment` is deliberately a smaller schema than `MatchResult`. The LLM only returns what it must judge, and Python fills in `requirement` and `category`. Asking the LLM to regenerate them previously caused schema errors, so don't widen it.
- **Chunking:** `vectorstore._build_chunks` makes one chunk per experience or project entry (not per bullet), plus one chunk each for skills and education.
- **Index persistence:** Chroma persists to `backend/data/chroma`. `build_index()` skips rebuilding if the collection is non-empty, so **after editing `resume_data.py` you must call `build_index(force=True)`** or delete `backend/data/chroma`, or retrieval will serve stale chunks.
- Embeddings: local `all-MiniLM-L6-v2` via sentence-transformers, lazy-loaded, normalized. The LLM is Groq via `langchain-groq` at temperature 0.
- Intended layout: FastAPI app in `backend/app/` (`routes/analyze.py` exposing `analyze_job_fit`, `schemas.py` for API models), a static frontend in `frontend/`, and an eval harness in `backend/eval/` (`eval/results/` is the output dir).
