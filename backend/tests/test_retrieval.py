from rag.vectorstore import _keyword_score


def test_keyword_overlap_scores_higher_than_no_overlap():
    query = "Docker containers"
    assert _keyword_score(query, "tools: Docker, Git, containers") > _keyword_score(query, "Built a plagiarism detector")
    assert _keyword_score(query, "Built a plagiarism detector") == 0.0
