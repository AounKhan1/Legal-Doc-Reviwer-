# Multi-Agent Legal Document Reviewer

A team of specialist AI agents reviews a contract in parallel, challenges each
other's findings in a structured debate round, and a Judge Agent synthesizes
a final, severity-scored risk report — CLI or Streamlit.

Built for CalderR Internship Program — Week 5.

## Why this design

A single-pass "summarize this contract" prompt gives one perspective and no
way to check its own blind spots. Splitting review into four specialist
mandates (risk, compliance, liability, obligations) surfaces different
issues from the same text, and the debate round forces disagreements into
the open instead of silently averaging them away. The Judge only sees
*post-debate* findings, so its final severity scores and dissent notes
reflect an argument that actually happened, not just four opinions stapled
together.

## Architecture

```mermaid
flowchart TD
    A[Document Ingestion] --> B1[Risk Agent]
    A --> B2[Compliance Agent]
    A --> B3[Liability Agent]
    A --> B4[Obligations Agent]
    B1 --> C[Debate Facilitator]
    B2 --> C
    B3 --> C
    B4 --> C
    C -->|structured challenge round| D[Judge Agent]
    D --> E[Markdown Report]
```

All four specialist nodes fan out from the same ingested document and run in
parallel (LangGraph joins on all four before advancing). The Debate
Facilitator groups related findings by clause topic (e.g. two agents both
flagging "Limitation of Liability"), stages a challenge/response turn
between them, and reconciles disagreement into a consensus severity — every
severity change is logged. Singleton findings (only one agent flagged them)
get a devil's-advocate peer challenge instead, so even a document with no
overlapping findings still produces a meaningful debate. The Judge Agent
then takes the post-debate findings, computes a confidence-weighted overall
risk score, and writes the final per-clause verdicts with dissent notes
where agents never fully converged.

### Agent roles

| Agent | Mandate |
|---|---|
| **Risk Agent** | Unfavorable terms and missing protections a reasonable counterparty would expect |
| **Compliance Agent** | Regulatory red flags (data protection, consumer protection, employment, industry rules) |
| **Liability Agent** | Liability caps, indemnification direction/scope, insurance, damages exclusions |
| **Obligations Agent** | Extracts obligations and deadlines; flags vague or unilaterally-modifiable ones |
| **Debate Facilitator** | Runs one structured challenge round, reconciles disagreement into consensus severities |
| **Judge Agent** | Confidence-weighted final verdicts, overall risk score, dissent notes |

## Project layout

```
legal-doc-reviewer/
├── src/
│   ├── state.py              # LangGraph state schema (TypedDicts)
│   ├── llm.py                 # Groq client wrapper + offline MOCK MODE fallback
│   ├── ingestion.py            # Loads a contract file into initial graph state
│   ├── graph.py                 # Builds the LangGraph pipeline
│   ├── report.py                 # Renders final state -> Markdown report
│   └── agents/
│       ├── base.py                  # Shared specialist-agent LLM call helper
│       ├── risk_agent.py
│       ├── compliance_agent.py
│       ├── liability_agent.py
│       ├── obligations_agent.py
│       ├── debate_facilitator.py     # Grouping, challenge/response, consensus logic
│       └── judge_agent.py             # Final verdicts + overall risk score
├── cli.py                       # CLI entry point
├── streamlit_app.py              # Streamlit UI with clause-level annotations
├── contracts/                      # 3 sample contract templates (generic, non-proprietary)
├── reports/                          # Generated per-clause risk reports (committed)
├── transcripts/                        # Generated debate logs, JSON (committed)
├── requirements.txt
└── .env.example
```

## Setup

```bash
cd legal-doc-reviewer
pip install -r requirements.txt
cp .env.example .env
# edit .env and add your free Groq API key from https://console.groq.com/keys
```

**No API key?** The system runs anyway in **MOCK MODE**: every LLM call is
replaced with a deterministic, clearly-labeled placeholder response so you
can still exercise the full pipeline (parallel review → debate → judge →
report) end-to-end. This is how the reports committed in `reports/` and
`transcripts/` in this repo were generated — swap in a real `GROQ_API_KEY`
to get genuine LLM-driven analysis instead.

## Usage

### CLI

```bash
# Review one contract
python cli.py contracts/nda_template.md

# Review all sample contracts
python cli.py contracts/*.md --out-dir reports
```

Each run writes:
- `reports/<name>_report.md` — the full Markdown risk report
- `transcripts/<name>_debate.json` — the raw debate transcript log

### Streamlit app

```bash
streamlit run streamlit_app.py
```

Pick a sample contract (or upload your own `.txt`/`.md`), click **Run
Multi-Agent Review**, and explore:
- **Annotated Contract** — the source text with clause-level highlights, color-coded by severity, hoverable for the flagging agent's reasoning
- **Risk Table** — per-clause severity, confidence, contributing agents, dissent
- **Debate Transcript** — every challenge/response turn
- **Full Report** — the same Markdown report as the CLI, downloadable

## Sample contracts

Three generic (non-proprietary, deliberately imperfect) contract templates
are included to exercise different risk profiles:

1. `nda_template.md` — Mutual NDA with a one-way indemnification clause and indefinite term
2. `freelance_agreement_template.md` — Independent Contractor Agreement with an asymmetric liability cap and broad IP assignment
3. `saas_agreement_template.md` — SaaS Subscription Agreement with auto-renewal, a liability cap that survives gross negligence, and a short data-export window

Their generated reports and debate transcripts are committed under
`reports/` and `transcripts/`.

## Evaluation criteria checklist

- ✅ All 4 specialist agents process the same document in parallel (LangGraph fan-out/join)
- ✅ Debate round produces at least one changed finding (enforced structurally — cross-agent reconciliation, devil's-advocate challenges for singletons, and a safety-net escalation)
- ✅ Judge Agent report includes severity scores (1–5) and dissent notes
- ✅ Streamlit shows clause-level annotations directly on the source text
- ✅ Three complete sample reports + debate transcripts committed to the repo

## Technical notes

- **State sharing**: a single `ReviewState` TypedDict flows through every node; specialist agents each write to their own key (`risk_findings`, etc.) so parallel writes never collide.
- **Debate grouping**: findings are grouped by simple keyword-topic matching (see `TOPIC_KEYWORDS` in `debate_facilitator.py`) — deliberately simple and inspectable rather than an embedding-similarity black box, since the goal is an auditable challenge round.
- **Confidence-weighted consensus**: the Judge's overall risk score weights each clause's severity by its post-debate confidence, so a high-severity-but-low-confidence outlier doesn't dominate the headline number.
- **MOCK MODE**: every LLM call site has a deterministic offline fallback, so CI, demos, and this repo's committed sample reports don't require a live API key.
