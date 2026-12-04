# Self-Reviewing LinkedIn Post Generator

**🚀 Live Demo:** https://linkedin-post-generator-xmmhe6yky7nailagabfejw.streamlit.app/
**💻 Source Code:** https://github.com/dhanashri-kaisare/linkedin-post-generator

Bounded Cyclic LangGraph Workflow · Tavily Live Grounding · Pydantic Critic Rubric# LinkedIn Post Generator - Multi-Agent System

A recruiter-proof multi-agent system built with LangGraph that generates, critiques, and refines LinkedIn posts.

## Architecture
- `app.py` - Streamlit UI
- `workflow/graph.py` - LangGraph workflow (Generator -> Critic -> Reflector)
- `workflow/nodes.py` - Agent nodes
- `workflow/state.py` - Shared state
- `tests/test_workflow.py` - Pytest tests for reflection loop + max revisions cap

## Run Locally
```bash
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
