"""The graph: coder -> tester -> (approved or too many rounds? end : critic -> coder again)."""
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from agent_langgraph.coder import make_coder
from agent_langgraph.critic import make_critic
from agent_langgraph.state import State
from agent_langgraph.tester import tester
from core.llm_router import LLMRouter

MAX_ROUNDS = 3              # the coder has at most 3 attempts


def next_step(state: State) -> str:
    """The conditional edge: decide where to go after the tester."""
    if state["approved"] or state["rounds"] >= MAX_ROUNDS:
        return "end"
    return "again"


def build_graph(router: LLMRouter, critic_router: LLMRouter | None = None) -> CompiledStateGraph:
    """Connect the nodes and return the graph, ready to run.

    The critic can use a different model (critic_router); by default it uses the coder's.
    """
    graph = StateGraph(State)
    graph.add_node("coder", make_coder(router))
    graph.add_node("tester", tester)
    graph.add_node("critic", make_critic(critic_router or router))
    graph.add_edge(START, "coder")
    graph.add_edge("coder", "tester")
    graph.add_conditional_edges("tester", next_step, {"again": "critic", "end": END})
    graph.add_edge("critic", "coder")
    return graph.compile()
