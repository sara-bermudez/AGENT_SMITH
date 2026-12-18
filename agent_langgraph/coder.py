"""The coder node: asks the LLM for a solution and puts the code in the tray."""
from collections.abc import Callable

from agent_langgraph.state import State
from core.extraction import extract_code
from core.llm_router import LLMRouter

SYSTEM_PROMPT = """You are an expert Python programmer.
Write the function that solves the task, with exactly the given signature.
Reply with ONE ```python code block and nothing else. Do not include the tests."""


def build_messages(state: State) -> list[dict[str, str]]:
    """Turn the tray into the conversation that the LLM reads."""
    prompt = f"Task: {state['task']}\nTests:\n" + "\n".join(state["test_imports"] + state["tests"])
    if state["feedback"]:                # round 2 or later: the tester found errors
        prompt += (f"\n\nYour previous code:\n{state['code']}"
                   f"\n\nIt failed:\n{state['feedback']}")
        if state["advice"]:              # the critic explained how to fix it
            prompt += f"\n\nAdvice from a reviewer:\n{state['advice']}"
        prompt += "\n\nFix it."
    return [{"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt}]


def make_coder(router: LLMRouter) -> Callable[[State], dict]:
    """Build the coder node. The node remembers the router, so the tray does not carry it."""
    def coder(state: State) -> dict:
        reply = router.generate(build_messages(state))
        extracted = extract_code(reply.text)
        code = extracted.code if extracted else ""       # "" = the reply had no code block
        return {"code": code, "rounds": state["rounds"] + 1}   # only what changes
    return coder
