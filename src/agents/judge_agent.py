"""
Judge Agent — weighs the (post-debate) specialist findings and produces the
final per-clause verdicts: severity score, confidence, contributing agents,
and a dissent note whenever agents did not fully converge.
"""
import json
from ..llm import call_llm
from ..state import ReviewState
from .debate_facilitator import _match_topic

JUDGE_SYSTEM_PROMPT = """You are the Judge Agent in a multi-agent legal review system.
You receive post-debate findings for one clause/topic from one or more specialist agents.
Write a concise final rationale (2-3 sentences) for the record. Return ONLY JSON:

{{"rationale": "..."}}
"""


def _judge_rationale(topic, entries, consensus_sev):
    lines = "\n".join(
        f"- [{agent}] severity={c.get('severity')} conf={c.get('confidence', 0.7)} :: {c.get('finding')}"
        for agent, c in entries
    )
    user_prompt = f"Topic: {topic}\nFinal severity: {consensus_sev}\n\n{lines}"
    agents_str = ", ".join(sorted({a.capitalize() for a, _ in entries}))
    fallback = (f"Weighing input from the {agents_str} Agent(s), the panel converges on a "
                f"severity of {consensus_sev}/5 for this clause after the debate round.")
    raw = call_llm(JUDGE_SYSTEM_PROMPT, user_prompt)
    try:
        rationale = json.loads(raw).get("rationale") or ""
        return rationale if rationale else fallback
    except Exception:
        return fallback


def judge_agent_node(state: ReviewState) -> ReviewState:
    agent_lists = {
        "risk": state.get("risk_findings", []),
        "compliance": state.get("compliance_findings", []),
        "liability": state.get("liability_findings", []),
        "obligations": state.get("obligations_findings", []),
    }

    # Group by topic (same grouping logic as the debate round) so clauses
    # flagged by multiple agents converge into a single verdict.
    groups = {}
    ungrouped = []
    for agent, clauses in agent_lists.items():
        for c in clauses:
            topic = _match_topic(c.get("clause_title", "") + " " + c.get("finding", ""))
            key = topic or f"__{c.get('clause_id')}"
            groups.setdefault(key, []).append((agent, c))

    verdicts = []
    total_weighted, total_weight = 0.0, 0.0

    for key, entries in groups.items():
        severities = [c.get("severity", 3) for _, c in entries]
        confidences = [c.get("confidence", 0.7) for _, c in entries]
        final_sev = round(sum(severities) / len(severities))
        final_conf = round(sum(confidences) / len(confidences), 2)
        contributing = sorted({a for a, _ in entries})

        dissent = None
        if len(set(severities)) > 1:
            spread = ", ".join(f"{a}={s}" for (a, _), s in zip(entries, severities))
            dissent = f"Agents did not fully converge on severity ({spread}); final score reflects the panel average."

        title = entries[0][1].get("clause_title", key.replace("__", ""))
        rationale = _judge_rationale(title, entries, final_sev)

        verdicts.append({
            "clause_id": entries[0][1].get("clause_id", key),
            "clause_title": title,
            "final_severity": final_sev,
            "confidence": final_conf,
            "contributing_agents": contributing,
            "dissent": dissent,
            "rationale": rationale,
        })

        weight = final_conf
        total_weighted += final_sev * weight
        total_weight += weight

    overall_risk = round(total_weighted / total_weight, 2) if total_weight else 0.0
    overall_conf = round(sum(v["confidence"] for v in verdicts) / len(verdicts), 2) if verdicts else 0.0

    verdicts.sort(key=lambda v: v["final_severity"], reverse=True)

    print(f"  [Judge Agent] {len(verdicts)} verdict(s) — overall risk {overall_risk}/5")

    return {
        "verdicts": verdicts,
        "overall_risk_score": overall_risk,
        "overall_confidence": overall_conf,
    }
