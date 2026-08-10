from .base import run_specialist
from ..state import ReviewState

MANDATE = (
    "Extract every concrete obligation each party has, with deadlines/timeframes where "
    "stated (payment schedules, deliverable dates, notice periods, renewal windows, "
    "cure periods). Flag obligations that are vague, undated, or unilaterally "
    "modifiable by one party."
)


def obligations_agent_node(state: ReviewState) -> ReviewState:
    clauses, summary = run_specialist(
        "obligations", MANDATE, state["document_text"], state["document_name"]
    )
    print(f"  [Obligations Agent] found {len(clauses)} issue(s)")
    return {"obligations_findings": clauses}
