"""Agent registry — maps names to graph factories."""
from typing import Callable

from langgraph.graph import StateGraph

AgentFactory = Callable[[], StateGraph]

_registry: dict[str, AgentFactory] = {}


def register_agent(name: str, factory: AgentFactory) -> None:
    _registry[name] = factory


def get_agent(name: str) -> StateGraph:
    factory = _registry.get(name)
    if factory is None:
        raise ValueError(f"Agent '{name}' not found. Available: {list(_registry.keys())}")
    return factory()


def list_agents() -> list[str]:
    return list(_registry.keys())


def _register_all() -> None:
    from app.agents.understanding.graph import build_understand_graph
    from app.agents.evidence_matching.graph import build_verify_graph
    from app.agents.pipeline.graph import build_pipeline_graph

    register_agent("understand", build_understand_graph)
    register_agent("verify", build_verify_graph)
    register_agent("pipeline", build_pipeline_graph)


_register_all()
