from types import SimpleNamespace

import pytest

from agent_langgraph.graph import MAX_ROUNDS, build_graph, next_step

GOOD = "```python\ndef double(x):\n    return x * 2\n```"
BROKEN = "```python\ndef double(x):\n    return x + 2\n```"


class FakeRouter:
    """A fake LLM: gives the replies we choose, in order, and remembers what it was asked."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.prompts = []

    def generate(self, messages):
        self.prompts.append(messages[-1]["content"])
        return SimpleNamespace(text=self.replies.pop(0))


def run_graph(router):
    """Run the whole graph on a small task and return the final tray."""
    return build_graph(router).invoke({
        "task": "Write a function that doubles a number.",
        "test_imports": [], "tests": ["assert double(5) == 10"],
        "code": "", "feedback": "", "approved": False, "rounds": 0,
    })


# ---------- Part A: next_step (the decision) ----------

@pytest.mark.parametrize("approved, rounds, expected", [
    (True, 1, "end"),
    (False, 1, "again"),
    (False, MAX_ROUNDS - 1, "again"),
    (False, MAX_ROUNDS, "end"),
])
def test_next_step(approved, rounds, expected):
    assert next_step({"approved": approved, "rounds": rounds}) == expected


# ---------- Part B: the whole graph (real sandbox, fake LLM) ----------

def test_good_code_is_approved_in_one_round():
    final = run_graph(FakeRouter(GOOD))
    assert final["approved"] is True
    assert final["rounds"] == 1


def test_coder_fixes_its_code_with_the_feedback():
    router = FakeRouter(BROKEN, GOOD)
    final = run_graph(router)
    assert final["approved"] is True
    assert final["rounds"] == 2
    assert "your function returned 7" in router.prompts[1]   # the errors reached the LLM


def test_stops_after_max_rounds():
    router = FakeRouter(*[BROKEN] * (MAX_ROUNDS + 1))        # one extra reply: it must not be used
    final = run_graph(router)
    assert final["approved"] is False
    assert len(router.prompts) == MAX_ROUNDS


def test_reply_without_code_is_rejected():
    router = FakeRouter("Sorry, I can't.", GOOD)
    final = run_graph(router)
    assert final["rounds"] == 2
    assert "no Python code block" in router.prompts[1]
