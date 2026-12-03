from __future__ import annotations

from typing import Any, cast

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from app.agents.critic import CriticAgent
from app.agents.extraction import ExtractionAgent
from app.agents.ingestion import IngestionAgent
from app.agents.normalization import NormalizationAgent
from app.agents.review import ReviewAgent
from app.agents.validation import ValidationAgent
from app.graph.state import LandGraphState
from app.llm.client import LLMClient


def build_land_graph(
    llm_client: LLMClient,
    auto_accept_threshold: float = 0.90,
    reject_threshold: float = 0.50,
    max_extraction_retries: int = 2,
    interrupt_for_hitl: bool = False,
) -> Any:
    """Build and compile the LangGraph multi-agent orchestrator."""
    ingestor = IngestionAgent(llm_client=llm_client)
    extractor = ExtractionAgent(llm_client=llm_client)
    normalizer = NormalizationAgent()
    validator = ValidationAgent()
    critic = CriticAgent(llm_client=llm_client)
    reviewer = ReviewAgent()

    def node_ingestion(state: LandGraphState) -> LandGraphState:
        return ingestor.run(state)

    def node_extraction(state: LandGraphState) -> LandGraphState:
        return extractor.run(state)

    def node_normalization(state: LandGraphState) -> LandGraphState:
        return normalizer.run(state)

    def node_validation(state: LandGraphState) -> LandGraphState:
        return validator.run(state)

    def node_prepare_retry(state: LandGraphState) -> LandGraphState:
        updated = dict(state)
        updated["retry_count"] = int(state.get("retry_count", 0)) + 1
        return cast(LandGraphState, updated)

    def node_critic(state: LandGraphState) -> LandGraphState:
        return critic.run(state)

    def node_review(state: LandGraphState) -> LandGraphState:
        return reviewer.run(state)

    def node_auto_accept(state: LandGraphState) -> LandGraphState:
        updated = dict(state)
        updated["route"] = "auto_accept"
        return cast(LandGraphState, updated)

    def node_reject(state: LandGraphState) -> LandGraphState:
        updated = dict(state)
        updated["route"] = "reject"
        return cast(LandGraphState, updated)

    def route_after_ingestion(state: LandGraphState) -> str:
        if state.get("route") == "human_review":
            return "review"
        return "extraction"

    def route_after_validation(state: LandGraphState) -> str:
        hint = state.get("extraction_hint")
        retries = int(state.get("retry_count", 0))
        if hint and retries < max_extraction_retries:
            return "prepare_retry"
        return "critic"

    def route_after_critic(state: LandGraphState) -> str:
        issues = state.get("issues", [])
        verdicts = state.get("critic_verdicts", [])
        conf = float(state.get("doc_confidence", 0.0))

        has_dispute = any(v.verdict == "disputed" for v in verdicts)
        has_high_issue = any(i.severity == "high" for i in issues)

        if conf < reject_threshold and not has_dispute:
            return "reject"
        if has_dispute or has_high_issue or conf < auto_accept_threshold:
            return "review"
        return "auto_accept"

    builder = StateGraph(LandGraphState)
    builder.add_node("ingestion", node_ingestion)
    builder.add_node("extraction", node_extraction)
    builder.add_node("normalization", node_normalization)
    builder.add_node("validation", node_validation)
    builder.add_node("prepare_retry", node_prepare_retry)
    builder.add_node("critic", node_critic)
    builder.add_node("review", node_review)
    builder.add_node("auto_accept", node_auto_accept)
    builder.add_node("reject", node_reject)

    builder.add_edge(START, "ingestion")
    builder.add_conditional_edges(
        "ingestion",
        route_after_ingestion,
        {"review": "review", "extraction": "extraction"},
    )
    builder.add_edge("extraction", "normalization")
    builder.add_edge("normalization", "validation")
    builder.add_conditional_edges(
        "validation",
        route_after_validation,
        {"prepare_retry": "prepare_retry", "critic": "critic"},
    )
    builder.add_edge("prepare_retry", "extraction")
    builder.add_conditional_edges(
        "critic",
        route_after_critic,
        {"auto_accept": "auto_accept", "review": "review", "reject": "reject"},
    )
    builder.add_edge("auto_accept", END)
    builder.add_edge("review", END)
    builder.add_edge("reject", END)

    checkpointer = MemorySaver() if interrupt_for_hitl else None
    interrupt_before = ["review"] if interrupt_for_hitl else None
    return builder.compile(checkpointer=checkpointer, interrupt_before=interrupt_before)
