"""See the whole loop with a fake LLM (free): uv run python -m agent_langgraph.try_loop"""
from types import SimpleNamespace

from agent_langgraph.graph import build_graph
from agent_langgraph.try_coder import TASK_FILE, load_state
from agent_langgraph.try_graph import print_steps
from agent_langgraph.try_tester import BROKEN_CODE, GOOD_CODE

ADVICE = "You return the elements of both tuples. Keep only the ones that appear in both."


class FakeRouter:
    """Gives fixed replies in order, and shows what each LLM node reads."""

    def __init__(self, *replies: str) -> None:
        self.replies = list(replies)

    def generate(self, messages: list[dict[str, str]]) -> SimpleNamespace:
        print(f">>> the LLM reads:\n{messages[-1]['content']}\n")
        return SimpleNamespace(text=self.replies.pop(0))


def main() -> None:
    router = FakeRouter(f"```python\n{BROKEN_CODE}\n```",     # coder, round 1: fails
                        ADVICE,                               # critic
                        f"```python\n{GOOD_CODE}\n```")       # coder, round 2: passes
    print_steps(build_graph(router), load_state(TASK_FILE))


if __name__ == "__main__":                    # required: the sandbox starts a new Python process
    main()
