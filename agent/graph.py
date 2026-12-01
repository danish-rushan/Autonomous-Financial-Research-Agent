"""LangGraph orchestration entry point for ARA.

The existing research engine remains the source of truth for tool execution,
calculations, synthesis and report generation. This graph adds an explicit,
validated application workflow around it and is used by the Streamlit UI.
"""
from __future__ import annotations

from typing import TypedDict
from langgraph.graph import StateGraph, END


class ARAState(TypedDict, total=False):
    query: str
    report: str
    status: str
    error: str


def _validate(state: ARAState) -> ARAState:
    query = str(state.get("query", "")).strip()
    if not query:
        return {"status": "failed", "error": "Enter a company and research question."}
    return {"query": query, "status": "ready"}


def _run_research(state: ARAState) -> ARAState:
    if state.get("status") != "ready":
        return state
    try:
        from agent.core import FinancialResearchAgent
        agent = FinancialResearchAgent()
        report = agent.generate_response(state["query"])
        if not isinstance(report, str) or not report.strip():
            return {"status": "failed", "error": "The agent returned an empty report."}
        if report.startswith("Agent Error:") or report.startswith("Research could not be completed"):
            return {"status": "failed", "error": report}
        return {"report": report, "status": "completed"}
    except Exception as exc:
        return {"status": "failed", "error": str(exc)}


def _validate_report(state: ARAState) -> ARAState:
    report = state.get("report", "")
    if state.get("status") == "completed" and len(report.strip()) < 300:
        return {"status": "failed", "error": "The generated report is unexpectedly short; inspect the agent output."}
    return state


def build_graph():
    workflow = StateGraph(ARAState)
    workflow.add_node("validate_request", _validate)
    workflow.add_node("research_and_report", _run_research)
    workflow.add_node("validate_report", _validate_report)
    workflow.set_entry_point("validate_request")
    workflow.add_conditional_edges(
        "validate_request",
        lambda state: "research_and_report" if state.get("status") == "ready" else END,
        {"research_and_report": "research_and_report", END: END},
    )
    workflow.add_edge("research_and_report", "validate_report")
    workflow.add_edge("validate_report", END)
    return workflow.compile()


ARA_GRAPH = build_graph()


def run_ara(query: str) -> dict:
    """Run ARA through its LangGraph workflow and return the final state."""
    return ARA_GRAPH.invoke({"query": query})
