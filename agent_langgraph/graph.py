"""The graph: coder -> reviewer -> (approved or too many rounds? end : coder again)."""
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from agent_langgraph.coder import make_coder
from agent_langgraph.reviewer import reviewer
from agent_langgraph.state import State
from core.llm_router import LLMRouter

MAX_ROUNDS = 3              # the coder has at most 3 attempts


def next_step(state: State) -> str:
    """The conditional edge: decide where to go after the reviewer."""
    if state["approved"] or state["rounds"] >= MAX_ROUNDS:
        return "end"
    return "again"


def build_graph(router: LLMRouter) -> CompiledStateGraph:
    """Connect the nodes and return the graph, ready to run."""
    graph = StateGraph(State)
    graph.add_node("coder", make_coder(router))
    graph.add_node("reviewer", reviewer)
    graph.add_edge(START, "coder")
    graph.add_edge("coder", "reviewer")
    graph.add_conditional_edges("reviewer", next_step, {"again": "coder", "end": END})
    return graph.compile()
