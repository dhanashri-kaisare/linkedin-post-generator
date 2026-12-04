# Self-Reviewing LinkedIn Post Generator

[![CI — LangGraph Workflow Tests](https://github.com/dhanashri-kaisare/linkedin-post-generator/actions/workflows/ci.yml/badge.svg)](https://github.com/dhanashri-kaisare/linkedin-post-generator/actions/workflows/ci.yml)
[![Live Demo](https://img.shields.io/badge/Streamlit-Live%20Demo-FF4B4B?logo=streamlit&logoColor=white)](https://linkedin-post-generator-xmmhe6yky7nailagabfejw.streamlit.app/)

**🚀 Live App:** [linkedin-post-generator-xmmhe6yky7nailagabfejw.streamlit.app](https://linkedin-post-generator-xmmhe6yky7nailagabfejw.streamlit.app/)  
**💻 Repository:** [github.com/dhanashri-kaisare/linkedin-post-generator](https://github.com/dhanashri-kaisare/linkedin-post-generator)

A **bounded, reflection-driven multi-agent system** built with **LangGraph**, **Groq**, **Tavily Search**, and **Pydantic** that researches technical topics, drafts high-signal LinkedIn posts, and runs an automated **Critic audit loop** to catch and eliminate unsupported claims before publishing.

---

## Architecture & Reflection Loop

```text
  ┌─────────┐     ┌──────────────────┐     ┌──────────────────┐     ┌──────────────────┐
  │  START  │ ──▶ │  Research Node   │ ──▶ │    Draft Node    │ ──▶ │   Critic Node    │
  └─────────┘     │ (Tavily Grounding│     │ (Grounded Writer │     │ (Pydantic Rubric │
                  │  + Fallback)     │     │  & Reviser)      │     │  & Audit Gate)   │
                  └──────────────────┘     └──────────────────┘     └────────┬─────────┘
                                                    ▲                        │
                                                    │  Fail (< 8/10 or       │ Pass (All >= 8/10 &
                                                    │  Unsupported Claims)   │ 0 Unsupported Claims)
                                                    │  & iter < max_rev      │ OR iter == max_rev
                                                    └────────────────────────┤
                                                                             ▼
                                                                       ┌───────────┐
                                                                       │    END    │
                                                                       └───────────┘
