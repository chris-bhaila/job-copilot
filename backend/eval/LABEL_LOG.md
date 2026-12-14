# Label and data changes made after seeing results

Every change below was made after looking at eval output. Each one moved a label toward what the resume text actually says.

- Dec 9: Removed "Docker" from resume_data.py. It was added by mistake and is not on the real resume. Index rebuilt.
- Dec 10: jd_01 "Recommendation..." partial -> strong (resume names a recommendation system).
- Dec 10: jd_01 "Client-facing communication..." partial -> none (resume states no such work).
- Dec 10: jd_02 "Hybrid search and reranking" none -> partial (IntegrityCheck builds a lexical + semantic similarity engine; labeled from memory originally).
- Dec 11: jd_09 "Caching and queues" none -> partial (IntegrityCheck line mentions a queued job pipeline; labeled from memory originally).

Pattern: two of these were "none" labels I made from memory that the resume text contradicted (hybrid search, caching and queues). Fix for future labeling: read the resume chunks before labeling.
