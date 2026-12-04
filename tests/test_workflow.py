from types import SimpleNamespace
from workflow.graph import build_graph, should_continue
from workflow.schemas import CritiqueResult


class FakeTavily:
    def search(self, query: str, search_depth: str = "basic", max_results: int = 4):
        return {
            "results": [
                {
                    "title": "Hybrid Search Benchmarks",
                    "url": "https://example.com/hybrid-rag",
                    "content": "Combining BM25 lexical search with dense vector embeddings improves exact keyword recall.",
                }
            ]
        }


class FakeDraftLLM:
    def __init__(self):
        self.calls = 0

    def invoke(self, messages):
        self.calls += 1
        return SimpleNamespace(content=f"Draft iteration {self.calls}: Hybrid search combines BM25 and dense vectors. #AI #RAG")


class FakeCriticLLM:
    def __init__(self, fail_first: bool = True):
        self.calls = 0
        self.fail_first = fail_first

    def invoke(self, messages) -> CritiqueResult:
        self.calls += 1
        if self.fail_first and self.calls == 1:
            return CritiqueResult(
                factual_grounding_score=6,
                hook_clarity_score=7,
                actionability_score=7,
                unsupported_claims=["Unverified 45% latency drop claim"],
                passed=True,  # Graph must override this to False because scores < 8!
                critique_feedback="Remove unverified latency stat and sharpen hook.",
            )
        return CritiqueResult(
            factual_grounding_score=9,
            hook_clarity_score=9,
            actionability_score=8,
            unsupported_claims=[],
            passed=True,
            critique_feedback="All claims verified against Tavily snippet.",
        )


def test_reflection_loop_revises_and_passes():
    graph = build_graph(
        tavily_client=FakeTavily(),
        draft_llm=FakeDraftLLM(),
        critic_llm=FakeCriticLLM(fail_first=True),
    )
    out = graph.invoke({
        "topic": "Hybrid RAG",
        "audience": "AI Engineers",
        "tone": "Crisp",
        "max_revisions": 3,
        "revision_count": 0,
        "sources": [],
        "current_draft": "",
        "latest_critique": None,
        "history": [],
        "search_status": "",
    })
    assert out["revision_count"] == 2
    assert len(out["history"]) == 2
    assert out["latest_critique"]["passed"] is True


def test_max_revisions_cap_prevents_infinite_loop():
    state = {
        "revision_count": 3,
        "max_revisions": 3,
        "latest_critique": {"passed": False},
    }
    assert should_continue(state) == "__end__"
