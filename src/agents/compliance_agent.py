from .base import run_specialist
from ..state import ReviewState

MANDATE = (
    "Check for regulatory red flags: data-protection/privacy law references (GDPR, CCPA), "
    "consumer-protection issues, employment/worker-classification risk, industry-specific "
    "compliance (e.g. HIPAA, PCI-DSS) if implicated by the contract's subject matter, and "
    "any clause that could conflict with mandatory law in a plausible governing jurisdiction."
)


def compliance_agent_node(state: ReviewState) -> ReviewState:
    clauses, summary = run_specialist(
        "compliance", MANDATE, state["document_text"], state["document_name"]
    )
    print(f"  [Compliance Agent] found {len(clauses)} issue(s)")
    return {"compliance_findings": clauses}
