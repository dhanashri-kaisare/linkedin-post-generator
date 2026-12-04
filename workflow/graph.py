import os
from typing import Any, Literal
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from langgraph.graph import END, START, StateGraph
from tavily import TavilyClient

from workflow.schemas import AgentState, CritiqueResult, DraftIteration, SourceItem

load_dotenv()

DEFAULT_MODEL = "llama-3.3-70b-versatile"


def get_llm(model_name: str = DEFAULT_MODEL, temperature: float = 0.3) -> ChatGroq:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError("Missing GROQ_API_KEY in environment or Streamlit secrets.")
    return ChatGroq(model=model_name, temperature=temperature, api_key=api_key)


def research_node(state: AgentState, tavily_client: Any = None) -> dict:
    """Retrieves live factual context from Tavily with graceful fallback."""
    topic = state["topic"]
    sources: list[dict] = []

    try:
        client = tavily_client or TavilyClient(api_key=os.getenv("TAVILY_API_KEY"))
        response = client.search(query=topic, search_depth="basic", max_results=4)
        for item in response.get("results", []):
            src = SourceItem(
                title=item.get("title", "Untitled Source"),
                url=item.get("url", ""),
                snippet=item.get("content", "")[:500],
            )
            sources.append(src.model_dump())
        status = f"Retrieved {len(sources)} verified web sources."
    except Exception as exc:
        status = f"Tavily search unavailable ({type(exc).__name__}); proceeding with strict no-fabrication constraint."

    return {
        "sources": sources,
        "search_status": status,
        "revision_count": 0,
        "history": [],
    }


def draft_node(state: AgentState, llm: Any = None) -> dict:
    """Generates an initial draft or revises based on structured Critic feedback."""
    model = llm or get_llm(temperature=0.35)
    iteration = state.get("revision_count", 0) + 1

    sources_block = "\n".join(
        f"- [{s['title']}]({s['url']}): {s['snippet']}" for s in state.get("sources", [])
    ) or "No external sources retrieved. Do NOT invent any statistics, percentages, or company benchmarks."

    critique = state.get("latest_critique")
    if critique and state.get("current_draft"):
        prompt = (
            f"Revise this LinkedIn post (Iteration {iteration}) using the Critic's exact audit.\n\n"
            f"TOPIC: {state['topic']}\n"
            f"AUDIENCE: {state['audience']} | TONE: {state['tone']}\n\n"
            f"PREVIOUS DRAFT:\n{state['current_draft']}\n\n"
            f"CRITIC FEEDBACK:\n{critique.get('critique_feedback', '')}\n"
            f"UNSUPPORTED CLAIMS TO REMOVE:\n{critique.get('unsupported_claims', [])}\n\n"
            f"GROUNDED SOURCES:\n{sources_block}\n\n"
            "Rules:\n"
            "1. Start with a crisp, high-signal 2-line hook (no clickbait emojis).\n"
            "2. Use short scannable paragraphs and 3-4 concrete bullet takeaways.\n"
            "3. Strictly eliminate any unsupported statistics or claims.\n"
            "4. Keep length between 140 and 240 words, ending with 3-4 relevant hashtags."
        )
    else:
        prompt = (
            f"Write a high-signal technical LinkedIn post about: {state['topic']}\n"
            f"TARGET AUDIENCE: {state['audience']} | TONE: {state['tone']}\n\n"
            f"GROUNDED SOURCES:\n{sources_block}\n\n"
            "Rules:\n"
            "1. Start with a strong 2-line engineering hook.\n"
            "2. Rely ONLY on the retrieved sources above or well-established engineering fundamentals—never invent numbers.\n"
            "3. Include 3-4 scannable bullet insights and a concise closing takeaway.\n"
            "4. Keep length between 140 and 240 words, ending with 3-4 relevant hashtags."
        )

    response = model.invoke([
        SystemMessage(content="You are a Principal AI & Data Engineer writing concise, factual LinkedIn posts."),
        HumanMessage(content=prompt),
    ])
    draft_text = response.content.strip()

    return {
        "current_draft": draft_text,
        "revision_count": iteration,
    }


def critic_node(state: AgentState, structured_llm: Any = None) -> dict:
    """Evaluates the current draft against a strict Pydantic rubric and retrieved sources."""
    if structured_llm is None:
        base_llm = get_llm(temperature=0.0)
        structured_llm = base_llm.with_structured_output(CritiqueResult)

    sources_block = "\n".join(
        f"- {s['title']}: {s['snippet']}" for s in state.get("sources", [])
    ) or "No external sources provided; flag ANY specific percentage, dollar figure, or benchmark as unsupported."

    audit_prompt = (
        "Audit the following LinkedIn post draft strictly against the retrieved sources.\n\n"
        f"RETRIEVED SOURCES:\n{sources_block}\n\n"
        f"DRAFT TO AUDIT:\n{state['current_draft']}\n\n"
        "Scoring Rules:\n"
        "- factual_grounding_score (1-10): Deduct heavily if ANY stat, benchmark, or claim is not backed by sources.\n"
        "- hook_clarity_score (1-10): Is the opening 2-line hook sharp and non-generic?\n"
        "- actionability_score (1-10): Does it give concrete engineering substance?\n"
        "- Set passed=True ONLY if all three scores are >= 8 AND unsupported_claims is empty."
    )

    result: CritiqueResult = structured_llm.invoke([
        SystemMessage(content="You are a strict technical editor auditing AI-generated drafts for hallucinations."),
        HumanMessage(content=audit_prompt),
    ])

    # Enforce deterministic gate regardless of model boolean slip
    strict_passed = (
        result.factual_grounding_score >= 8
        and result.hook_clarity_score >= 8
        and result.actionability_score >= 8
        and len(result.unsupported_claims) == 0
    )
    result.passed = strict_passed
    critique_dict = result.model_dump()

    iteration_record = DraftIteration(
        iteration=state["revision_count"],
        draft_text=state["current_draft"],
        critique=result,
    ).model_dump()

    updated_history = list(state.get("history", [])) + [iteration_record]

    return {
        "latest_critique": critique_dict,
        "history": updated_history,
    }


def should_continue(state: AgentState) -> Literal["draft", "__end__"]:
    """Bounded routing edge: stops when rubric passes OR max_revisions is reached."""
    critique = state.get("latest_critique") or {}
    if critique.get("passed") is True:
        return "__end__"
    if state.get("revision_count", 0) >= state.get("max_revisions", 3):
        return "__end__"
    return "draft"


def build_graph(tavily_client: Any = None, draft_llm: Any = None, critic_llm: Any = None):
    """Compiles the bounded self-reviewing LangGraph workflow."""
    builder = StateGraph(AgentState)

    builder.add_node("research", lambda s: research_node(s, tavily_client=tavily_client))
    builder.add_node("draft", lambda s: draft_node(s, llm=draft_llm))
    builder.add_node("critic", lambda s: critic_node(s, structured_llm=critic_llm))

    builder.add_edge(START, "research")
    builder.add_edge("research", "draft")
    builder.add_edge("draft", "critic")
    builder.add_conditional_edges(
        "critic",
        should_continue,
        {
            "draft": "draft",
            "__end__": END,
        },
    )

    return builder.compile()