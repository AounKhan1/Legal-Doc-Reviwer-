"""Render the final ReviewState into a Markdown risk report."""
from datetime import datetime
from .state import ReviewState
from .llm import MOCK_MODE

SEVERITY_LABEL = {5: "Critical", 4: "High", 3: "Moderate", 2: "Low", 1: "Minimal"}


def _sev_badge(sev: int) -> str:
    return f"**{sev}/5 — {SEVERITY_LABEL.get(sev, 'Unknown')}**"


def generate_report(state: ReviewState) -> str:
    name = state.get("document_name", "contract")
    verdicts = state.get("verdicts", [])
    debate_log = state.get("debate_log", [])
    changed = state.get("changed_findings", [])
    overall_risk = state.get("overall_risk_score", 0.0)
    overall_conf = state.get("overall_confidence", 0.0)

    lines = []
    lines.append(f"# Legal Risk Assessment — {name}")
    lines.append("")
    lines.append(f"*Generated {datetime.now().strftime('%Y-%m-%d %H:%M')}"
                  + (" — MOCK MODE (no GROQ_API_KEY set, illustrative output)*" if MOCK_MODE else "*"))
    lines.append("")
    lines.append("## Overall Assessment")
    lines.append("")
    lines.append(f"- **Overall Risk Score:** {overall_risk}/5")
    lines.append(f"- **Overall Confidence:** {overall_conf}")
    lines.append(f"- **Clauses Reviewed:** {len(verdicts)}")
    lines.append(f"- **Findings Changed During Debate:** {len(changed)}")
    lines.append("")

    lines.append("## Per-Clause Risk Table")
    lines.append("")
    lines.append("| Clause | Severity | Confidence | Contributing Agent(s) | Dissent |")
    lines.append("|---|---|---|---|---|")
    for v in verdicts:
        agents = ", ".join(a.capitalize() for a in v.get("contributing_agents", []))
        dissent = v.get("dissent") or "—"
        lines.append(
            f"| {v.get('clause_title')} | {_sev_badge(v.get('final_severity', 0))} | "
            f"{v.get('confidence')} | {agents} | {dissent} |"
        )
    lines.append("")

    lines.append("## Detailed Findings & Judge Rationale")
    lines.append("")
    for v in verdicts:
        lines.append(f"### {v.get('clause_title')} ({_sev_badge(v.get('final_severity', 0))})")
        lines.append(f"- **Contributing agents:** {', '.join(a.capitalize() for a in v.get('contributing_agents', []))}")
        lines.append(f"- **Confidence:** {v.get('confidence')}")
        if v.get("dissent"):
            lines.append(f"- **Dissent:** {v.get('dissent')}")
        lines.append(f"- **Judge rationale:** {v.get('rationale')}")
        lines.append("")

    lines.append("## Debate Transcript (Challenge Round)")
    lines.append("")
    if debate_log:
        for turn in debate_log:
            lines.append(f"**Round {turn.get('round')} — {turn.get('challenger', '?').capitalize()} → "
                          f"{turn.get('target_agent', '?').capitalize()}** "
                          f"(clause `{turn.get('target_clause_id')}`, outcome: *{turn.get('outcome')}*)")
            lines.append(f"- Challenge: {turn.get('challenge')}")
            lines.append(f"- Response: {turn.get('response')}")
            lines.append("")
    else:
        lines.append("_No debate turns were triggered for this document._")
        lines.append("")

    lines.append("## Agent Attribution — Raw Findings by Specialist")
    lines.append("")
    for role, key in [("Risk", "risk_findings"), ("Compliance", "compliance_findings"),
                       ("Liability", "liability_findings"), ("Obligations", "obligations_findings")]:
        findings = state.get(key, [])
        lines.append(f"### {role} Agent ({len(findings)} finding(s))")
        for c in findings:
            lines.append(f"- **[{c.get('clause_id')}] {c.get('clause_title')}** "
                         f"(severity {c.get('severity')}, confidence {c.get('confidence', 'n/a')}): "
                         f"{c.get('finding')}")
            lines.append(f"  > \"{c.get('quote')}\"")
        lines.append("")

    return "\n".join(lines)
