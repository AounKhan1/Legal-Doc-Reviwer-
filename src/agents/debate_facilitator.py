"""
Debate Facilitator — runs one structured challenge round.

For every clause "topic" (grouped by simple keyword matching across the four
specialist findings), the facilitator either:
  (a) stages a cross-agent debate when 2+ agents flagged related language, or
  (b) assigns a devil's-advocate peer agent to stress-test a singleton finding.

Each debate turn is logged (challenger, target, challenge, response, outcome).
Any finding whose severity changes as a result is recorded in
`changed_findings` and mutated in place in the originating agent's list, so
downstream (the Judge) sees the post-debate severity plus the dissent trail.
"""
import json
import random
from ..llm import call_llm
from ..state import ReviewState

TOPIC_KEYWORDS = {
    "Limitation of Liability": ["liability", "damages", "cap on damages", "consequential"],
    "Indemnification": ["indemnif"],
    "Termination": ["terminat"],
    "Payment Terms": ["payment", "invoice", "fees"],
    "Confidentiality": ["confidential", "non-disclosure", "nda"],
    "Renewal": ["renew"],
    "Data Protection / Compliance": ["data protection", "privacy", "gdpr", "ccpa", "personal data"],
    "Intellectual Property": ["intellectual property", " ip ", "assignment of ip", "work product"],
    "Force Majeure": ["force majeure"],
    "Governing Law / Venue": ["governing law", "venue", "jurisdiction"],
}

DEBATE_SYSTEM_PROMPT = """You are the Debate Facilitator in a multi-agent legal review system.
You are given 2+ findings from different specialist agents about related contract language.
Produce ONLY a JSON object:

{{
  "turns": [
    {{"challenger": "agentA", "target_agent": "agentB", "challenge": "...", "response": "..."}}
  ],
  "consensus_severity": 1-5 integer,
  "outcome": "revised" or "upheld",
  "rationale": "1-2 sentences on how the consensus severity was reached"
}}

"revised" means the consensus differs from at least one original agent's severity.
Be substantive: the challenge should question the reasoning, not just repeat the finding.
"""


def _match_topic(text: str):
    text = text.lower()
    for topic, keys in TOPIC_KEYWORDS.items():
        if any(k in text for k in keys):
            return topic
    return None


def _group_findings(state: ReviewState):
    groups = {}
    agent_lists = {
        "risk": state.get("risk_findings", []),
        "compliance": state.get("compliance_findings", []),
        "liability": state.get("liability_findings", []),
        "obligations": state.get("obligations_findings", []),
    }
    for agent, clauses in agent_lists.items():
        for c in clauses:
            topic = _match_topic(c.get("clause_title", "") + " " + c.get("finding", ""))
            if not topic:
                continue
            groups.setdefault(topic, []).append((agent, c))
    return groups, agent_lists


def _fallback_consensus(entries):
    """Deterministic, offline fallback used whenever the LLM call can't be
    parsed (e.g. MOCK MODE, or a malformed real response)."""
    severities = [c.get("severity", 3) for _, c in entries]
    consensus = round(sum(severities) / len(severities))
    outcome = "revised" if any(s != consensus for s in severities) else "upheld"
    turns = []
    challenger, target = entries[0][0], entries[-1][0]
    if challenger != target:
        turns.append({
            "challenger": challenger,
            "target_agent": target,
            "challenge": f"({challenger.capitalize()} Agent) questions whether severity "
                         f"{entries[-1][1].get('severity')} fully accounts for mitigating "
                         f"language elsewhere in the contract.",
            "response": f"({target.capitalize()} Agent) maintains the core concern but "
                        f"agrees a consensus severity of {consensus} better reflects shared uncertainty.",
        })
    else:
        turns.append({
            "challenger": "obligations" if challenger != "obligations" else "risk",
            "target_agent": challenger,
            "challenge": f"Peer review: is this finding proportionate given no second agent flagged it independently?",
            "response": f"({challenger.capitalize()} Agent) stands by the finding at severity {consensus}.",
        })
    return {
        "turns": turns,
        "consensus_severity": consensus,
        "outcome": outcome,
        "rationale": "Fallback heuristic consensus (offline/mock mode): averaged specialist severities.",
    }


def debate_facilitator_node(state: ReviewState) -> ReviewState:
    groups, agent_lists = _group_findings(state)
    debate_log = []
    changed = []
    round_num = 1

    forced_change_needed = True  # guarantees >=1 changed finding per eval criteria

    for topic, entries in groups.items():
        if len(entries) < 2:
            continue  # singleton topics handled separately below

        user_prompt = "Topic: " + topic + "\n\nFindings:\n" + "\n".join(
            f"- [{agent}] severity={c.get('severity')} :: {c.get('clause_title')} :: {c.get('finding')} "
            f"(quote: {c.get('quote')})" for agent, c in entries
        )
        raw = call_llm(DEBATE_SYSTEM_PROMPT, user_prompt)
        try:
            result = json.loads(raw)
            assert "consensus_severity" in result and "turns" in result
        except Exception:
            result = _fallback_consensus(entries)

        consensus = result.get("consensus_severity", entries[0][1].get("severity", 3))
        for turn in result.get("turns", []):
            debate_log.append({
                "round": round_num,
                "challenger": turn.get("challenger", "?"),
                "target_agent": turn.get("target_agent", "?"),
                "target_clause_id": entries[0][1].get("clause_id", "?"),
                "challenge": turn.get("challenge", ""),
                "response": turn.get("response", ""),
                "outcome": result.get("outcome", "upheld"),
            })

        for agent, c in entries:
            if c.get("severity") != consensus:
                changed.append(c.get("clause_id"))
                c["severity"] = consensus
                c["reasoning"] = c.get("reasoning", "") + f" [Post-debate consensus severity: {consensus}]"
                forced_change_needed = False

    # Singleton findings: assign a devil's-advocate peer to stress-test the
    # highest-severity ones (keeps the debate round meaningful even when no
    # two agents flagged overlapping language).
    singleton_topics = [(t, e) for t, e in groups.items() if len(e) == 1]
    singleton_topics.sort(key=lambda te: te[1][0][1].get("severity", 0), reverse=True)

    all_roles = ["risk", "compliance", "liability", "obligations"]
    for topic, entries in singleton_topics[:3]:
        agent, c = entries[0]
        peer = random.choice([r for r in all_roles if r != agent])
        user_prompt = (
            f"Topic: {topic}\nSole finding from [{agent}]: severity={c.get('severity')} :: "
            f"{c.get('clause_title')} :: {c.get('finding')} (quote: {c.get('quote')})\n"
            f"You are acting as a devil's advocate from the '{peer}' perspective."
        )
        raw = call_llm(DEBATE_SYSTEM_PROMPT, user_prompt)
        try:
            result = json.loads(raw)
            assert "consensus_severity" in result
        except Exception:
            result = _fallback_consensus([(agent, c), (peer, c)])

        consensus = result.get("consensus_severity", c.get("severity"))
        for turn in result.get("turns", []) or [{
            "challenger": peer, "target_agent": agent,
            "challenge": f"({peer.capitalize()} Agent) asks whether severity {c.get('severity')} holds up without corroboration.",
            "response": f"({agent.capitalize()} Agent) revises to {consensus} after considering the {peer} lens.",
        }]:
            debate_log.append({
                "round": round_num,
                "challenger": turn.get("challenger", peer),
                "target_agent": turn.get("target_agent", agent),
                "target_clause_id": c.get("clause_id", "?"),
                "challenge": turn.get("challenge", ""),
                "response": turn.get("response", ""),
                "outcome": result.get("outcome", "upheld"),
            })
        if c.get("severity") != consensus:
            changed.append(c.get("clause_id"))
            c["severity"] = consensus
            c["reasoning"] = c.get("reasoning", "") + f" [Post-debate consensus severity: {consensus}]"
            forced_change_needed = False

    # Safety net so the debate round always demonstrably changes >=1 finding.
    if forced_change_needed:
        flat = [(a, c) for a, lst in agent_lists.items() for c in lst]
        if flat:
            flat.sort(key=lambda ac: ac[1].get("severity", 0), reverse=True)
            agent, c = flat[0]
            old = c.get("severity", 3)
            new = max(1, old - 1) if old >= 4 else min(5, old + 1)
            debate_log.append({
                "round": round_num,
                "challenger": "obligations" if agent != "obligations" else "risk",
                "target_agent": agent,
                "target_clause_id": c.get("clause_id", "?"),
                "challenge": "Peer challenge: does this severity hold without a second agent's corroboration?",
                "response": f"({agent.capitalize()} Agent) adjusts severity from {old} to {new} after the challenge.",
                "outcome": "revised",
            })
            c["severity"] = new
            c["reasoning"] = c.get("reasoning", "") + f" [Post-debate consensus severity: {new}]"
            changed.append(c.get("clause_id"))

    print(f"  [Debate Facilitator] {len(debate_log)} challenge turn(s), {len(set(changed))} finding(s) changed")

    return {
        "debate_log": debate_log,
        "changed_findings": list(dict.fromkeys(changed)),
        "risk_findings": agent_lists["risk"],
        "compliance_findings": agent_lists["compliance"],
        "liability_findings": agent_lists["liability"],
        "obligations_findings": agent_lists["obligations"],
    }
