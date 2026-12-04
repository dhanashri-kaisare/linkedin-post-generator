import os
import streamlit as st
from workflow.graph import build_graph

# Secrets safely load karo - local pe file na ho toh crash nahi hoga
try:
    secrets = st.secrets
except Exception:
    secrets = {}

for key in ["GROQ_API_KEY", "TAVILY_API_KEY"]:
    if key in secrets and not os.getenv(key):
        os.environ[key] = secrets[key]

st.set_page_config(
    page_title="Self-Reviewing Technical Content Agent | LangGraph",
    page_icon="🤖",
    layout="wide",
)

st.title("🤖 Self-Reviewing Technical Content Agent")
st.caption("Bounded Cyclic LangGraph Workflow · Tavily Live Grounding · Pydantic Critic Rubric")

with st.sidebar:
    st.header("Workflow Controls")
    audience = st.selectbox(
        "Target Audience",
        ["AI & Data Engineers", "Technical Recruiters & Hiring Managers", "Software Developers", "Startup Founders"],
    )
    tone = st.selectbox(
        "Writing Tone",
        ["Crisp & Architectural", "Analytical & Data-Driven", "Practical Builder"],
    )
    max_revisions = st.slider("Max Reflection Iterations", min_value=1, max_value=3, value=2)
    st.markdown("---")
    st.markdown(
        "**Pass Gate:**\n"
        "- Grounding Score ≥ 8/10\n"
        "- Hook Clarity ≥ 8/10\n"
        "- Actionability ≥ 8/10\n"
        "- `0` Unsupported Claims"
    )

topic = st.text_input(
    "Enter a technical topic or engineering takeaway:",
    value="Why Hybrid Search (BM25 + Dense Embeddings) with Cross-Encoder Reranking Beats Naive Vector RAG",
)

if st.button("Run Multi-Agent Reflection Workflow", type="primary"):
    if not topic.strip():
        st.warning("Please enter a topic first.")
        st.stop()

    if not os.getenv("GROQ_API_KEY"):
        st.error("GROQ_API_KEY is missing. Add it to `.env` locally or Streamlit Cloud Secrets.")
        st.stop()

    with st.spinner("Running Research → Draft → Critic reflection loop..."):
        graph = build_graph()
        result = graph.invoke({
            "topic": topic.strip(),
            "audience": audience,
            "tone": tone,
            "max_revisions": max_revisions,
            "revision_count": 0,
            "sources": [],
            "current_draft": "",
            "latest_critique": None,
            "history": [],
            "search_status": "",
        })

    history = result.get("history", [])
    final_critique = result.get("latest_critique") or {}
    final_post = result.get("current_draft", "")

    # Top KPI Strip
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Iterations Used", f"{result.get('revision_count', 1)} / {max_revisions}")
    c2.metric("Factual Grounding", f"{final_critique.get('factual_grounding_score', 0)} / 10")
    c3.metric("Hook Clarity", f"{final_critique.get('hook_clarity_score', 0)} / 10")
    c4.metric("Rubric Status", "PASSED ✅" if final_critique.get("passed") else "MAX CAP REACHED ⚠️")

    tab1, tab2, tab3 = st.tabs([
        "📝 Final LinkedIn Post",
        "🔍 Reflection Audit Trace (Drafts & Scores)",
        "🌐 Grounded Sources (Tavily)",
    ])

    with tab1:
        st.subheader("Publication-Ready Draft")
        st.text_area("Copy-ready post:", value=final_post, height=300)
        st.caption(f"Word count: {len(final_post.split())} words · Character count: {len(final_post)} chars")

    with tab2:
        st.subheader("Step-by-Step Critic Evaluation")
        for step in history:
            crit = step.get("critique") or {}
            badge = "PASSED ✅" if crit.get("passed") else "NEEDS REVISION 🔁"
            with st.expander(f"Iteration {step['iteration']} — {badge}", expanded=True):
                s1, s2, s3 = st.columns(3)
                s1.metric("Grounding", f"{crit.get('factual_grounding_score', 0)}/10")
                s2.metric("Hook", f"{crit.get('hook_clarity_score', 0)}/10")
                s3.metric("Actionability", f"{crit.get('actionability_score', 0)}/10")
                if crit.get("unsupported_claims"):
                    st.error(f"Flagged Unsupported Claims: {crit['unsupported_claims']}")
                st.info(f"**Critic Feedback:** {crit.get('critique_feedback', '')}")
                st.markdown("**Draft Snapshot:**")
                st.code(step["draft_text"], language="markdown")

    with tab3:
        st.subheader("Retrieved Web Grounding")
        st.caption(result.get("search_status", ""))
        sources = result.get("sources", [])
        if not sources:
            st.info("No external sources returned (strict anti-hallucination prompt active).")
        for idx, src in enumerate(sources, start=1):
            st.markdown(f"**{idx}. [{src['title']}]({src['url']})**")
            st.write(src["snippet"])
            st.markdown("---")
