from .base import run_specialist
from ..state import ReviewState

MANDATE = (
    "Identify unfavorable or one-sided terms and MISSING protections a reasonable "
    "counterparty would expect (e.g. no cap on liability for the other side, no SLA, "
    "no right to cure, missing termination-for-cause rights, unfavorable renewal terms). "
    "Focus on commercial risk, not just legality."
)


def risk_agent_node(state: ReviewState) -> ReviewState:
    clauses, summary = run_specialist(
        "risk", MANDATE, state["document_text"], state["document_name"]
    )
    print(f"  [Risk Agent] found {len(clauses)} issue(s)")
    return {"risk_findings": clauses}
