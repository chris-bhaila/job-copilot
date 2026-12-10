from rag.vectorstore import retrieve

queries = [
    "Docker and containerization experience",
    "REST API design experience",
    "PostgreSQL familiarity",
    "Python development",
]
for q in queries:
    print(f"\n=== {q}")
    for mode in ("vector", "hybrid"):
        print(f"{mode:<7}", [r["id"] for r in retrieve(q, top_k=3, mode=mode)])