from .base import run_specialist
from ..state import ReviewState

MANDATE = (
    "Map liability exposure: limitation-of-liability caps and carve-outs, indemnification "
    "obligations (direction, scope, and whether mutual), insurance requirements, "
    "consequential/indirect damages exclusions, and any gap where one party bears "
    "disproportionate downside risk relative to the other."
)


def liability_agent_node(state: ReviewState) -> ReviewState:
    clauses, summary = run_specialist(
        "liability", MANDATE, state["document_text"], state["document_name"]
    )
    print(f"  [Liability Agent] found {len(clauses)} issue(s)")
    return {"liability_findings": clauses}
