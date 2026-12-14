

# Job Copilot

Paste a job description and see how well a resume fits it, requirement by requirement. Each requirement is matched against retrieved resume evidence (RAG), rated strong / partial / none, and gets a drafted resume bullet grounded only in the retrieved text.

**[Live demo (sample data)](https://krackenn05-job-copilot.static.hf.space)** | Stack: FastAPI, LangChain, Groq, ChromaDB, Sentence-BERT, Alpine.js, Tailwind | 11 pytest tests | Dockerfile included

The hosted demo runs on sample data because the backend needs Python and an LLM key, and I'm using free services only. To run the real thing:

    podman build -t job-copilot .
    podman run --rm -p 7860:7860 --env-file .env job-copilot

Then open http://127.0.0.1:7860. (`docker` works the same way.)



## Evaluation

I hand-labeled 114 job requirements against my resume (strong / partial / none) across 9 real postings:

- **Dev set:** 4 postings, 59 requirements. Used to find and fix problems.
- **Held-out test set:** 5 postings, 55 requirements. Labeled before the prompt was frozen and run once the prompt was final.

Labeling rule: **strong** = the resume directly states the skill or activity; **partial** = related or adjacent work, or coursework only; **none** = nothing in the resume.

### Held-out test results (hybrid retrieval, 3 runs, 159 of 165 samples completed; 6 failed on provider rate limits)

These numbers were produced at git tag `eval-2026-12-12`, against the resume data as of that date. The resume data was later updated to match my current CV (it now includes this project and the LangChain/RAG skills), so re-running the eval on `main` will not reproduce them. To reproduce them, check out the tag.

| Metric                                             | Result          |
| -------------------------------------------------- | --------------- |
| Exact-level accuracy                               | 81%             |
| False-claim rate (said you have a skill you don't) | 1.3% (1 of 76)  |
| Retrieval hit@3                                    | 29/29           |
| Agreement with my label on none / strong / partial | 99% / 85% / 21% |

Vector-only retrieval was slightly weaker in the single-run comparison: hit@3 25/28 vs 28/28, because short skill queries like "Git" or "REST APIs" are best found by exact keyword match. Accuracy was within one item (78% vs 80%), so I don't claim a general accuracy difference.

### Limitations

- **The `partial` level is unreliable.** The model agrees with me on only 21% of partial labels and usually answers `none`. The tool is conservative by design, so the fit score is a lower bound. It under-scored my best-fit roles by about 15 points.
- **The fit score is noisy.** Identical runs differ by up to about 9 points (the model is not deterministic).
- Small data: one resume, one labeler, 55 test requirements. 3 runs repeat the same items and are not 3x the data.
- Hybrid weights (0.6 vector / 0.4 keyword) are untuned, the index is only 10 chunks, and hit@3 counts any one correct chunk.
- The JD parser splits "Laravel or Django" into two required items.
- Drafted bullets can slightly reword resume text (one example changed what was "designed"). Review every bullet.
- Metrics apply to my hand-structured resume only, not to uploaded resumes.

### Label changes after seeing results

See eval/LABEL_LOG.md. Five changes were made after looking at eval output:

- **Resume data (1):** "Docker" was added to `resume_data.py` by mistake and was removed.
- **Labeling rule clarified (2):** two `jd_01` labels were changed once I pinned down what strong and partial mean.
- **`none` labels made from memory (2):** `jd_02` and `jd_09` were `none`, but the resume text showed related work, so both became `partial`.

`jd_09` is in the held-out test set, so one held-out label changed after I had seen results. The other four changes touch the dev set or the resume data.
