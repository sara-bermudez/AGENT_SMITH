"""The critic node: an LLM that reads the failed code and gives advice. It never writes code."""
from collections.abc import Callable

from agent_langgraph.state import State
from core.llm_router import LLMRouter

SYSTEM_PROMPT = """You are a senior Python code reviewer.
A programmer's function failed its tests. Explain why it fails and how to fix it.
The tests are the source of truth. If the task text and the tests disagree, trust the tests:
say clearly what the tests expect (the type and the values to return), even if the task
text says something different.
Reply with 1-3 short sentences of advice in plain words. Never write code."""


def build_messages(state: State) -> list[dict[str, str]]:
    """Turn the tray into the conversation that the critic reads: ALL the tests, not only
    the failed ones, so it can see what the tests really expect."""
    all_tests = "\n".join(state["test_imports"] + state["tests"])
    prompt = (f"Task: {state['task']}\n\nAll the tests:\n{all_tests}"
              f"\n\nCode:\n{state['code'] or '(no code)'}"
              f"\n\nTest errors:\n{state['feedback']}")
    return [{"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt}]


def make_critic(router: LLMRouter) -> Callable[[State], dict]:
    """Build the critic node. The node remembers the router, like the coder."""
    def critic(state: State) -> dict:
        reply = router.generate(build_messages(state))
        return {"advice": reply.text.strip()}
    return critic
