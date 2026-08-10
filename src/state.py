"""Shared state schema passed between LangGraph nodes."""
from typing import TypedDict, List, Dict, Any, Optional


class ClauseFinding(TypedDict, total=False):
    clause_id: str
    clause_title: str
    quote: str
    finding: str
    severity: int          # 1-5, as originally proposed by the specialist agent
    category: str          # risk | compliance | liability | obligations
    reasoning: str
    confidence: float       # 0-1, agent's self-reported confidence


class DebateTurn(TypedDict, total=False):
    round: int
    challenger: str
    target_agent: str
    target_clause_id: str
    challenge: str
    response: str
    outcome: str            # "revised" | "upheld" | "escalated"


class JudgeVerdict(TypedDict, total=False):
    clause_id: str
    clause_title: str
    final_severity: int
    confidence: float
    contributing_agents: List[str]
    dissent: Optional[str]
    rationale: str


class ReviewState(TypedDict, total=False):
    document_text: str
    document_name: str

    risk_findings: List[ClauseFinding]
    compliance_findings: List[ClauseFinding]
    liability_findings: List[ClauseFinding]
    obligations_findings: List[ClauseFinding]

    debate_log: List[DebateTurn]
    changed_findings: List[str]     # clause_ids whose severity/finding changed during debate

    verdicts: List[JudgeVerdict]
    overall_risk_score: float
    overall_confidence: float
    final_report_md: str
