import json
from ..llm import call_llm

SPECIALIST_INSTRUCTIONS = """You are a specialist legal-review agent analyzing a contract.
Return ONLY a JSON object with this exact shape, no prose outside the JSON:

{{
  "agent": "{role}",
  "clauses": [
    {{
      "clause_id": "short id like R1, C1, L1, O1",
      "clause_title": "short label for the clause/issue",
      "quote": "the exact relevant excerpt from the contract, <= 40 words",
      "finding": "one or two sentence description of the issue",
      "severity": 1-5 integer (5 = severe, 1 = minor),
      "category": "{role}",
      "reasoning": "why this matters, referencing your mandate",
      "confidence": 0.0-1.0 float, how confident you are in this finding
    }}
  ],
  "summary": "2-3 sentence overview of this agent's overall assessment"
}}

Only flag clauses relevant to your specific mandate below. Be concrete and cite the contract's actual language in "quote".
"""


def run_specialist(role: str, mandate: str, document_text: str, document_name: str):
    system_prompt = SPECIALIST_INSTRUCTIONS.format(role=role) + f"\n\nYour mandate: {mandate}"
    user_prompt = f"Contract name: {document_name}\n\nContract text:\n---\n{document_text}\n---"
    raw = call_llm(system_prompt, user_prompt)
    try:
        data = json.loads(raw)
        clauses = data.get("clauses", [])
        summary = data.get("summary", "")
    except (json.JSONDecodeError, AttributeError):
        clauses, summary = [], "(parse error — no findings extracted)"
    return clauses, summary
