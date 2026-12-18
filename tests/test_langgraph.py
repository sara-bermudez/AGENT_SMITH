from types import SimpleNamespace

import pytest

from agent_langgraph.critic import build_messages
from agent_langgraph.graph import MAX_ROUNDS, build_graph, next_step

GOOD = "```python\ndef double(x):\n    return x * 2\n```"
ADVICE = "Multiply, do not add."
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
        "code": "", "feedback": "", "advice": "", "approved": False, "rounds": 0,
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


def test_coder_fixes_its_code_with_the_feedback_and_the_advice():
    router = FakeRouter(BROKEN, ADVICE, GOOD)                # coder, critic, coder
    final = run_graph(router)
    assert final["approved"] is True
    assert final["rounds"] == 2
    assert "your function returned 7" in router.prompts[1]   # the errors reached the critic
    assert "your function returned 7" in router.prompts[2]   # ...and the coder
    assert ADVICE in router.prompts[2]                       # the advice reached the coder


def test_stops_after_max_rounds():
    router = FakeRouter(*[BROKEN, ADVICE] * (MAX_ROUNDS + 1))    # extra replies: must not be used
    final = run_graph(router)
    assert final["approved"] is False
    assert final["rounds"] == MAX_ROUNDS
    assert len(router.prompts) == MAX_ROUNDS * 2 - 1         # no critic after the last round


def test_reply_without_code_is_rejected():
    router = FakeRouter("Sorry, I can't.", ADVICE, GOOD)
    final = run_graph(router)
    assert final["rounds"] == 2
    assert "no Python code block" in router.prompts[1]


# ---------- Part C: what the critic reads ----------

def test_critic_sees_all_the_tests_not_only_the_failed_ones():
    state = {
        "task": "Find the difference between the sums of even and odd digits.",
        "test_imports": ["import math"],
        "tests": ["assert is_Diff(12345) == False", "assert is_Diff(1212112) == True"],
        "code": "def is_Diff(n):\n    return 0", "advice": "", "approved": False, "rounds": 1,
        "feedback": "FAILED: assert is_Diff(1212112) == True",          # only ONE test failed
    }
    system, user = build_messages(state)
    assert "trust the tests" in system["content"]
    assert "import math" in user["content"]
    assert "assert is_Diff(12345) == False" in user["content"]       # the test that passed too
