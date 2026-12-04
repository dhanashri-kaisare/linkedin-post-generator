from typing import List, Optional, TypedDict
from pydantic import BaseModel, Field


class SourceItem(BaseModel):
    title: str = Field(description="Title of the retrieved web source")
    url: str = Field(description="Source URL")
    snippet: str = Field(description="Key factual excerpt from the source")


class CritiqueResult(BaseModel):
    factual_grounding_score: int = Field(
        ge=1, le=10,
        description="1-10 score verifying all claims/stats match retrieved Tavily snippets without hallucination"
    )
    hook_clarity_score: int = Field(
        ge=1, le=10,
        description="1-10 score on strength of the opening 2-line hook and readability"
    )
    actionability_score: int = Field(
        ge=1, le=10,
        description="1-10 score on concrete engineering takeaways vs generic fluff"
    )
    unsupported_claims: List[str] = Field(
        default_factory=list,
        description="Any claim, number, or benchmark in the draft not supported by retrieved sources"
    )
    passed: bool = Field(
        description="True ONLY if all three scores are >= 8 and unsupported_claims is empty"
    )
    critique_feedback: str = Field(
        description="Specific, actionable instructions to fix weak hooks or remove unsupported claims"
    )


class DraftIteration(BaseModel):
    iteration: int
    draft_text: str
    critique: Optional[CritiqueResult] = None


class AgentState(TypedDict):
    topic: str
    audience: str
    tone: str
    max_revisions: int
    revision_count: int
    sources: List[dict]
    current_draft: str
    latest_critique: Optional[dict]
    history: List[dict]
    search_status: str
