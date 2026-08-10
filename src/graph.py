"""
Builds the LangGraph state machine:

  START
    ├──> risk_agent          ─┐
    ├──> compliance_agent     ├──> debate_facilitator ──> judge_agent ──> END
    ├──> liability_agent      │
    └──> obligations_agent   ─┘

The four specialist nodes fan out from START and all feed into
debate_facilitator, which LangGraph will not run until all four have
completed (standard join-on-all-incoming-edges behavior) — this is what
gives us true parallel review of the same document.
"""
from langgraph.graph import StateGraph, START, END
from .state import ReviewState
from .agents import (
    risk_agent_node,
    compliance_agent_node,
    liability_agent_node,
    obligations_agent_node,
    debate_facilitator_node,
    judge_agent_node,
)


def build_graph():
    graph = StateGraph(ReviewState)

    graph.add_node("risk_agent", risk_agent_node)
    graph.add_node("compliance_agent", compliance_agent_node)
    graph.add_node("liability_agent", liability_agent_node)
    graph.add_node("obligations_agent", obligations_agent_node)
    graph.add_node("debate_facilitator", debate_facilitator_node)
    graph.add_node("judge_agent", judge_agent_node)

    # Fan-out: all four specialists start in parallel from START
    for node in ["risk_agent", "compliance_agent", "liability_agent", "obligations_agent"]:
        graph.add_edge(START, node)
        graph.add_edge(node, "debate_facilitator")

    graph.add_edge("debate_facilitator", "judge_agent")
    graph.add_edge("judge_agent", END)

    return graph.compile()


def run_pipeline(document_text: str, document_name: str) -> ReviewState:
    from .state import ReviewState as RS
    initial_state = RS(
        document_text=document_text,
        document_name=document_name,
        risk_findings=[], compliance_findings=[],
        liability_findings=[], obligations_findings=[],
        debate_log=[], changed_findings=[], verdicts=[],
    )
    app = build_graph()
    final_state = app.invoke(initial_state)
    return final_state
