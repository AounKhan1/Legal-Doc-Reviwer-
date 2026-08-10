"""
Thin wrapper around the Groq chat-completions API.

If no GROQ_API_KEY is set, the wrapper falls back to a deterministic
MOCK MODE so the whole pipeline (graph wiring, debate logic, report
generation, Streamlit UI) can still be run and demoed end-to-end
without an API key. Mock responses are clearly labeled as such in
the report output.
"""
import os
import json
import random
from dotenv import load_dotenv

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

MOCK_MODE = GROQ_API_KEY == "" or GROQ_API_KEY == "your_groq_api_key_here"

_client = None
if not MOCK_MODE:
    from groq import Groq
    _client = Groq(api_key=GROQ_API_KEY)


def call_llm(system_prompt: str, user_prompt: str, temperature: float = 0.2,
             json_mode: bool = True) -> str:
    """Call the LLM and return raw text content. Falls back to a mock
    response generator when no API key is configured."""
    if MOCK_MODE:
        return _mock_response(system_prompt, user_prompt)

    kwargs = dict(
        model=GROQ_MODEL,
        temperature=temperature,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    resp = _client.chat.completions.create(**kwargs)
    return resp.choices[0].message.content


# ---------------------------------------------------------------------------
# MOCK MODE — deterministic, offline stand-in for the LLM so the pipeline is
# fully runnable/demoable without network access or an API key.
# ---------------------------------------------------------------------------
_MOCK_CLAUSE_BANK = [
    ("Termination for Convenience", 4,
     "Only one party may terminate without cause on short notice, leaving the other party exposed."),
    ("Limitation of Liability", 5,
     "Liability cap is set far below realistic exposure and excludes carve-outs for gross negligence."),
    ("Indemnification", 4,
     "Indemnification obligations run one-way with no mutual carve-back."),
    ("Payment Terms", 3,
     "Payment window is long relative to deliverable cadence, creating cash-flow risk."),
    ("Confidentiality", 2,
     "Confidentiality survival period is undefined, creating ambiguity after termination."),
    ("Governing Law & Venue", 3,
     "Venue is set in a jurisdiction inconvenient/unfavorable to one party."),
    ("IP Assignment", 4,
     "IP assignment language is broad enough to capture pre-existing IP without carve-out."),
    ("Data Protection / Compliance", 5,
     "No explicit reference to applicable data-protection regulation despite handling personal data."),
    ("Force Majeure", 2,
     "Force majeure clause is narrowly scoped and may not cover modern disruption events."),
    ("Renewal / Auto-Renewal", 3,
     "Auto-renewal clause lacks a clear opt-out notice window."),
]


def _mock_response(system_prompt: str, user_prompt: str) -> str:
    role = "generic"
    for key in ["risk", "compliance", "liability", "obligations", "debate", "judge"]:
        if key in system_prompt.lower():
            role = key
            break

    rng = random.Random(hash((role, user_prompt[:50])) % (2**32))

    if role == "debate" or role == "judge":
        # These callers expect a structured object handled by their own
        # mock branches in agents/graph code; return a minimal shell.
        return json.dumps({"note": "mock", "role": role})

    n = rng.randint(2, 3)
    picks = rng.sample(_MOCK_CLAUSE_BANK, n)
    clauses = []
    for i, (name, sev, reason) in enumerate(picks, start=1):
        clauses.append({
            "clause_id": f"{role[:1].upper()}{i}",
            "clause_title": name,
            "quote": f"[Representative excerpt related to '{name}' — see source contract]",
            "finding": reason,
            "severity": sev if role != "obligations" else min(sev, 3),
            "category": role,
            "reasoning": f"({role.capitalize()} Agent, MOCK MODE) {reason}",
            "confidence": round(rng.uniform(0.55, 0.9), 2),
        })
    return json.dumps({
        "agent": role,
        "clauses": clauses,
        "summary": f"({role.capitalize()} Agent, MOCK MODE) Identified {len(clauses)} notable clause(s)."
    })
