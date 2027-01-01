"""
Stage 1: UNDERSTAND — Biến HSMT thành yêu cầu có cấu trúc.

Sub-graph: extract_pdf → extract_toc → extract_requirements
Input: pdf_path, work_dir
Output: markdown_path, toc, requirements
"""
import logging
import time
from typing import TypedDict

from langgraph.graph import StateGraph, END

from app.agents.shared.pdf_pipeline import process_pdf
from app.agents.shared.toc_extractor import extract_toc
from app.agents.shared.requirement_extractor import extract_requirements

logger = logging.getLogger(__name__)


class UnderstandState(TypedDict, total=False):
    # Input
    pdf_path: str
    work_dir: str
    # Output
    markdown_path: str
    total_pages: int
    extraction_method: str
    toc: dict
    requirements: list[dict]
    # Meta
    errors: list[str]
    node_timings: dict


def node_extract_pdf(state: UnderstandState) -> dict:
    """PDF → Markdown with bbox annotations."""
    logger.info(f"[understand/extract_pdf] {state['pdf_path']}")
    t0 = time.time()
    result = process_pdf(state["pdf_path"], output_dir=state["work_dir"])
    return {
        "markdown_path": result.markdown_path,
        "total_pages": result.total_pages,
        "extraction_method": result.extraction_method,
        "node_timings": {**state.get("node_timings", {}), "extract_pdf": round(time.time() - t0, 1)},
    }


def node_extract_toc(state: UnderstandState) -> dict:
    """TOC extraction — identifies sections + priorities."""
    logger.info(f"[understand/extract_toc]")
    t0 = time.time()
    toc = extract_toc(state["markdown_path"], output_dir=state["work_dir"])
    logger.info(f"[understand/extract_toc] {len(toc.get('cau_truc', []))} sections")
    return {
        "toc": toc,
        "node_timings": {**state.get("node_timings", {}), "extract_toc": round(time.time() - t0, 1)},
    }


def node_extract_requirements(state: UnderstandState) -> dict:
    """Full text → structured requirements with source page tracing."""
    logger.info(f"[understand/extract_requirements]")
    t0 = time.time()
    requirements = extract_requirements(state["markdown_path"], state.get("toc"), state["work_dir"])
    logger.info(f"[understand/extract_requirements] {len(requirements)} requirements")
    return {
        "requirements": requirements,
        "node_timings": {**state.get("node_timings", {}), "extract_requirements": round(time.time() - t0, 1)},
    }


def build_understand_graph() -> StateGraph:
    graph = StateGraph(UnderstandState)
    graph.add_node("extract_pdf", node_extract_pdf)
    graph.add_node("extract_toc", node_extract_toc)
    graph.add_node("extract_requirements", node_extract_requirements)
    graph.set_entry_point("extract_pdf")
    graph.add_edge("extract_pdf", "extract_toc")
    graph.add_edge("extract_toc", "extract_requirements")
    graph.add_edge("extract_requirements", END)
    return graph
