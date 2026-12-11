# PROGRESS.md

Job-Application Copilot: paste a JD, get per-requirement resume matches, grounded bullets and a weighted fit score.

Last updated: 2026-11-26

## Status

Checks were run with `backend/venv/bin/python` from `backend/`. `GROQ_API_KEY` is set in `.env` (value not read or printed).

| # | Item | Status | Evidence |
|---|------|--------|----------|
| 1 | Skeleton, requirements.txt, .gitignore, .env.example | Done | `backend/requirements.txt` has `--extra-index-url .../whl/cpu`; venv has `torch 2.14.1+cpu`, `cuda False`. `.gitignore` and `.env.example` (`GROQ_API_KEY=`) exist. Packages are unpinned. `backend/eval/results/` is empty, so the `.gitkeep` that `.gitignore` expects is missing. |
| 2 | `rag/resume_data.py` | Done | 109 lines: SKILLS, EXPERIENCE (1), PROJECTS, EDUCATION. It produces 10 chunks. |
| 3 | `embeddings.py` + `vectorstore.py` | Done | `get_collection()` returned 10 chunks (ids include `skills`, `education`). `retrieve()` returned ranked results with distances for 4 test queries. |
| 4 | `jd_parser.py` | Done | `check_matcher.py` parsed a sample JD into 6 `Requirement`s (`Requirement`/`ParsedJD` Pydantic models, `with_structured_output`). `check_jd_parser.py` not run separately. |
| 5 | `matcher.py` | Done (accuracy unproven) | One LLM call per requirement plus one for parsing, and the weighted score is implemented (`_compute_fit_score`). `check_matcher.py` ran end to end in 16s and printed `Fit score: 40.0/100`. Requirements are judged sequentially. |
| 6 | Retrieval bug (Docker / REST API scored "none") | Broken | Still reproduces: Docker and REST API requirements came back `none` in the run above. See Known issues 1 and 2. |
| 7 | Eval harness | Not started | `eval/test_jds.jsonl` and `eval/run_eval.py` are 0 bytes. `eval/results/` is empty. There is no parsed-JD cache. |
| 8 | FastAPI `/analyze` | Partial | `app/main.py`, `routes/analyze.py` and `schemas.py` are written. `app` imports, and the OpenAPI schema lists `/api/analyze` (note the `/api` prefix). No HTTP request was sent. Files are uncommitted. |
| 9 | Dockerfile + pytest tests | Not started | `backend/Dockerfile` is 0 bytes. `backend/tests/` is empty. `pytest -q` printed `no tests ran`. |
| 10 | Frontend | Not started | `frontend/index.html`, `app.js` and `styles.css` are 0 bytes. |
| 11 | Deployment + README with eval results | Not started | `README.md` is 0 bytes. No deployment config. |

## Known issues

1. **There is no hybrid retrieval in the repo.** `retrieve()` is defined once, at `backend/rag/vectorstore.py:99`. It is pure vector search (`collection.query`, line 105). No keyword/BM25/hybrid code exists in the working tree, in `git log -S hybrid`, in other branches (only `main`), or in the stash. The 20/100 result came from code that is not here, so it is lost, uncommitted elsewhere, or was reverted. The "last definition wins" theory does not apply.
2. **Root cause of the Docker/REST misses (observed).** "Docker" appears only in `resume_data.py:12` and "REST APIs" only in `resume_data.py:11`, both in the SKILLS dict, so the `skills` chunk is the only evidence. For "Docker and containerization" the top 3 chunks were `dwellcasa`, `nahusha_internship` and `ecommerce_scraper`. For "REST API design" they were `dwellcasa`, `nahusha_internship` and `secure_skills_hub`. The `skills` chunk is not in the top 3 for either, and `matcher.py:64` uses `top_k=3`. By contrast, it ranks first for "PostgreSQL" and "Python". Long project chunks outrank the short skills chunk on these queries.
3. **Matcher can't recover from a retrieval miss.** `matcher.py:64` retrieves 3 chunks and the LLM sees only those, so a miss becomes a confident "none" (e.g. "Docker ... does not mention Docker"). This is by design, so the fix belongs in retrieval.
4. **Scoring ambiguity on years-of-experience requirements.** "2+ years Python" scored `partial` because durations aren't in the resume. Decide whether that's intended before hand-labeling eval data.
5. **Repo hygiene.** `backend/app/{main,routes/analyze,schemas}.py` and `CLAUDE.md` are uncommitted. `CLAUDE.md` still says the app files are empty placeholders.
6. **No tests, no determinism handling.** There is no JD-parse cache, and gpt-oss is not fully deterministic, so repeated runs will vary.

## Next 3 actions

1. Fix retrieval before building the eval. Options are a top-k of 5 or more, always including the `skills` chunk, or keyword boost on `SKILLS` terms. Re-run `check_matcher.py` to confirm Docker and REST API are no longer `none`. If the old hybrid code exists somewhere, recover it and compare.
2. Build the eval: hand-label 15-20 JDs in `eval/test_jds.jsonl` and cache the parsed JDs. Write `eval/run_eval.py` to report match accuracy before and after the retrieval fix.
3. Smoke-test `POST /api/analyze` with a real request, add `backend/tests/` (scoring math, `none` leaves `drafted_bullet` null, `/api/analyze` returns 200), then commit.

## Resume-ready claims

Only things verified to exist. Numbers still needed are in brackets.

- Built a RAG pipeline (local all-MiniLM-L6-v2 embeddings, ChromaDB over 10 resume chunks) that retrieves resume evidence per job requirement. [Needs: retrieval hit-rate X% -> Y% on N labeled requirements.]
- Built an LLM JD parser (Groq `openai/gpt-oss-120b`, Pydantic structured output) and a per-requirement matcher that outputs strong/partial/none judgments, grounded bullets and a weighted 0-100 fit score. [Needs: match accuracy X% -> Y% on N labeled JDs.]
- FastAPI endpoint `POST /api/analyze` exists but is unexercised. [Needs: a verified request and p50 latency; one sample run took about 16s for 6 requirements.]

Not claimable yet: eval results, tests, Docker image, frontend and deployment.

## Changelog

- 2026-11-26: Initial PROGRESS.md.
