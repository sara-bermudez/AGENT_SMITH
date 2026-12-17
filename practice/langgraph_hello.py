from typing import TypedDict
from langgraph.graph import StateGraph, START, END

class State(TypedDict):          # the "tray" that travels between nodes
    code: str
    approved: bool
    rounds: int

def coder(state: State) -> dict:
    rounds = state["rounds"] + 1
    print(f"coder: writing version {rounds}")
    return {"code": f"version {rounds}", "rounds": rounds}   # only what changes

def reviewer(state: State) -> dict:
    ok = state["rounds"] >= 2                                 # fake: approves on round 2
    print(f"reviewer: {state['code']} -> {'OK' if ok else 'try again'}")
    return {"approved": ok}

def next_step(state: State) -> str:                           # the conditional edge
    if state["approved"] or state["rounds"] >= 3:
        return "end"
    return "again"

graph = StateGraph(State)
graph.add_node("coder", coder)
graph.add_node("reviewer", reviewer)
graph.add_edge(START, "coder")
graph.add_edge("coder", "reviewer")
graph.add_conditional_edges("reviewer", next_step, {"again": "coder", "end": END})
app = graph.compile()

print(app.invoke({"code": "", "approved": False, "rounds": 0}))