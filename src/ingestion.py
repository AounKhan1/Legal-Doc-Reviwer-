"""Document ingestion: load a contract file into the initial graph state."""
import os
from .state import ReviewState


def load_document(path: str) -> ReviewState:
    if not os.path.exists(path):
        raise FileNotFoundError(f"Contract file not found: {path}")

    with open(path, "r", encoding="utf-8") as f:
        text = f.read()

    return ReviewState(
        document_text=text,
        document_name=os.path.basename(path),
        risk_findings=[],
        compliance_findings=[],
        liability_findings=[],
        obligations_findings=[],
        debate_log=[],
        changed_findings=[],
        verdicts=[],
    )
