"""
Chroma vector store: turns resume_data.py into retrievable chunks,
persists them to disk, and exposes retrieval for the matcher.
"""

from pathlib import Path
import chromadb
import re

from .resume_data import SKILLS, EXPERIENCE, PROJECTS, EDUCATION
from .embeddings import embed_texts

_PERSIST_DIR = Path(__file__).resolve().parent.parent / "data" / "chroma"
_COLLECTION_NAME = "resume_chunks"

_client = None
_collection = None


def _get_client():
    global _client
    if _client is None:
        _client = chromadb.PersistentClient(path=str(_PERSIST_DIR))
    return _client


def _build_chunks():
    """
    One chunk per project/experience entry (not per-bullet), so a
    retrieval returns enough context to draft a grounded bullet rather
    than a single dangling sentence.
    """
    chunks = []

    for exp in EXPERIENCE:
        text = (
            f"{exp['title']} at {exp['org']} ({exp['period']}).\n"
            + "\n".join(f"- {b}" for b in exp["bullets"])
        )
        chunks.append({"id": exp["id"], "text": text,
                        "metadata": {"type": "experience", "name": exp["title"]}})

    for proj in PROJECTS:
        text = (
            f"Project: {proj['name']}. Stack: {', '.join(proj['stack'])}.\n"
            + "\n".join(f"- {b}" for b in proj["bullets"])
        )
        chunks.append({"id": proj["id"], "text": text,
                        "metadata": {"type": "project", "name": proj["name"]}})

    # Skills as their own chunk too -- a JD line like "experience with
    # Docker" should match the skills list even if no bullet names it.
    skills_text = "Skills:\n" + "\n".join(
        f"{category}: {', '.join(items)}" for category, items in SKILLS.items()
    )
    chunks.append({"id": "skills", "text": skills_text,
                    "metadata": {"type": "skills", "name": "Skills"}})

    edu_text = (
        f"{EDUCATION['degree']} from {EDUCATION['institution']} ({EDUCATION['status']}).\n"
        f"Coursework: {', '.join(EDUCATION['coursework'])}"
    )
    chunks.append({"id": "education", "text": edu_text,
                    "metadata": {"type": "education", "name": "Education"}})

    return chunks


def build_index(force: bool = False):
    """Embed all resume chunks into Chroma. Safe to call repeatedly --
    skips rebuilding unless force=True or the collection is empty."""
    client = _get_client()
    collection = client.get_or_create_collection(_COLLECTION_NAME)

    if collection.count() > 0 and not force:
        return collection

    if force and collection.count() > 0:
        existing_ids = collection.get()["ids"]
        if existing_ids:
            collection.delete(ids=existing_ids)

    chunks = _build_chunks()
    ids = [c["id"] for c in chunks]
    texts = [c["text"] for c in chunks]
    metadatas = [c["metadata"] for c in chunks]
    embeddings = embed_texts(texts)

    collection.add(ids=ids, documents=texts, metadatas=metadatas, embeddings=embeddings)
    return collection


def get_collection():
    global _collection
    if _collection is None:
        _collection = build_index()
    return _collection

def _tokens(text: str) -> set[str]:
    """Lowercase word tokens with a crude plural strip, so 'APIs' matches 'API'."""
    words = re.findall(r"[a-z0-9+#]+", text.lower())
    return {w[:-1] if len(w) > 3 and w.endswith("s") else w for w in words}


_STOPWORDS = {"and", "the", "with", "for", "of", "in", "to", "or", "a", "an",
              "experience", "years", "year", "familiarity", "proficient", "knowledge"}


def _keyword_score(query: str, text: str) -> float:
    q = _tokens(query) - _STOPWORDS
    if not q:
        return 0.0
    return len(q & _tokens(text)) / len(q)


def retrieve(query: str, top_k: int = 3, mode: str = "hybrid"):
    """mode='vector' is the old behavior; mode='hybrid' adds a keyword-overlap
    boost so literal hits (e.g. 'Docker' in the skills chunk) are not outranked
    by long project chunks. The 0.6/0.4 weights are untuned; eval will tune them."""
    collection = get_collection()
    query_embedding = embed_texts([query])[0]
    n = min(top_k * 3, collection.count())
    res = collection.query(query_embeddings=[query_embedding], n_results=n)

    cands = []
    for i in range(len(res["ids"][0])):
        text, dist = res["documents"][0][i], res["distances"][0][i]
        kw = _keyword_score(query, text)
        combined = 0.6 * (1.0 / (1.0 + dist)) + 0.4 * kw
        cands.append({
            "id": res["ids"][0][i], "text": text,
            "metadata": res["metadatas"][0][i],
            "distance": dist, "keyword_score": kw, "combined_score": combined,
        })

    key = (lambda c: -c["combined_score"]) if mode == "hybrid" else (lambda c: c["distance"])
    return sorted(cands, key=key)[:top_k]