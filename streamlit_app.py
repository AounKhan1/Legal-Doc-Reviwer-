import os
import sys
import glob
import html
import streamlit as st

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.ingestion import load_document
from src.graph import build_graph
from src.report import generate_report
from src.llm import MOCK_MODE

st.set_page_config(page_title="Legal Document Reviewer", layout="wide")

SEVERITY_COLOR = {5: "#ff4d4d", 4: "#ff9933", 3: "#ffd633", 2: "#99cc66", 1: "#66cc99"}


def annotate_document(document_text: str, all_findings: list) -> str:
    """Wrap each finding's quoted excerpt in a colored <mark> span so the
    Streamlit view shows clause-level annotations directly on the source text."""
    escaped = html.escape(document_text)
    for c in sorted(all_findings, key=lambda c: len(c.get("quote", "")), reverse=True):
        quote = c.get("quote", "").strip()
        if not quote or quote.startswith("["):  # skip mock placeholder quotes
            continue
        esc_quote = html.escape(quote)
        if esc_quote in escaped:
            color = SEVERITY_COLOR.get(c.get("severity", 3), "#ffd633")
            tooltip = html.escape(f"{c.get('clause_title', '')} — severity {c.get('severity')}/5: {c.get('finding', '')}")
            span = (f'<mark style="background-color:{color}55; border-bottom:2px solid {color};" '
                    f'title="{tooltip}">{esc_quote}</mark>')
            escaped = escaped.replace(esc_quote, span, 1)
    return f'<div style="white-space:pre-wrap; font-family: Georgia, serif; line-height:1.6;">{escaped}</div>'


st.title("⚖️ Multi-Agent Legal Document Reviewer")
st.caption("Risk · Compliance · Liability · Obligations agents debate, then a Judge Agent renders the final verdict.")

if MOCK_MODE:
    st.warning("Running in **MOCK MODE** — no `GROQ_API_KEY` found in `.env`. "
               "Findings below are illustrative placeholders that demonstrate the full "
               "pipeline (parallel review → debate → judge → report) without calling an LLM. "
               "Add a key to `.env` for real analysis.")

sample_files = sorted(glob.glob("contracts/*.md") + glob.glob("contracts/*.txt"))
col1, col2 = st.columns([2, 1])

with col1:
    choice = st.selectbox("Choose a sample contract", ["— upload my own —"] + sample_files)
    uploaded = None
    if choice == "— upload my own —":
        uploaded = st.file_uploader("Upload a contract (.txt or .md)", type=["txt", "md"])

with col2:
    st.write("")
    st.write("")
    run_clicked = st.button("Run Multi-Agent Review", type="primary", use_container_width=True)

if run_clicked:
    if uploaded is not None:
        document_text = uploaded.read().decode("utf-8")
        document_name = uploaded.name
    elif choice != "— upload my own —":
        with open(choice, "r", encoding="utf-8") as f:
            document_text = f.read()
        document_name = os.path.basename(choice)
    else:
        st.error("Please select a sample or upload a contract first.")
        st.stop()

    with st.spinner("Running parallel specialist review, debate round, and judge synthesis..."):
        state = {
            "document_text": document_text, "document_name": document_name,
            "risk_findings": [], "compliance_findings": [],
            "liability_findings": [], "obligations_findings": [],
            "debate_log": [], "changed_findings": [], "verdicts": [],
        }
        app = build_graph()
        final_state = app.invoke(state)

    st.session_state["final_state"] = final_state
    st.session_state["document_text"] = document_text

if "final_state" in st.session_state:
    fs = st.session_state["final_state"]
    doc_text = st.session_state["document_text"]

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Overall Risk Score", f"{fs.get('overall_risk_score', 0)}/5")
    m2.metric("Overall Confidence", fs.get("overall_confidence", 0))
    m3.metric("Clauses Reviewed", len(fs.get("verdicts", [])))
    m4.metric("Findings Changed in Debate", len(fs.get("changed_findings", [])))

    tab1, tab2, tab3, tab4 = st.tabs(
        ["📄 Annotated Contract", "📊 Risk Table", "🗣️ Debate Transcript", "🧑‍⚖️ Full Report"]
    )

    all_findings = (fs.get("risk_findings", []) + fs.get("compliance_findings", [])
                     + fs.get("liability_findings", []) + fs.get("obligations_findings", []))

    with tab1:
        st.markdown("Hover a highlighted passage to see which agent flagged it and why.")
        st.markdown(annotate_document(doc_text, all_findings), unsafe_allow_html=True)

    with tab2:
        rows = []
        for v in fs.get("verdicts", []):
            rows.append({
                "Clause": v.get("clause_title"),
                "Severity": f"{v.get('final_severity')}/5",
                "Confidence": v.get("confidence"),
                "Agents": ", ".join(a.capitalize() for a in v.get("contributing_agents", [])),
                "Dissent": v.get("dissent") or "—",
            })
        st.dataframe(rows, use_container_width=True)
        for v in fs.get("verdicts", []):
            with st.expander(f"{v.get('clause_title')} — {v.get('final_severity')}/5"):
                st.write(v.get("rationale"))
                if v.get("dissent"):
                    st.info(v.get("dissent"))

    with tab3:
        for turn in fs.get("debate_log", []):
            st.markdown(f"**Round {turn.get('round')} — {turn.get('challenger', '?').capitalize()} → "
                        f"{turn.get('target_agent', '?').capitalize()}** "
                        f"(clause `{turn.get('target_clause_id')}` — *{turn.get('outcome')}*)")
            st.write(f"🗨️ Challenge: {turn.get('challenge')}")
            st.write(f"↩️ Response: {turn.get('response')}")
            st.divider()

    with tab4:
        report_md = generate_report(fs)
        st.markdown(report_md)
        st.download_button("Download Report (.md)", report_md,
                            file_name=f"{fs.get('document_name', 'contract')}_report.md")
