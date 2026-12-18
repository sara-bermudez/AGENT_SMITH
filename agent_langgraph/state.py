"""The "tray" that travels between the nodes of the graph."""
from typing import TypedDict


class State(TypedDict):
    task: str          # the MBPP problem text
    test_imports: list[str]   # imports that the tests need (often empty)
    tests: list[str]   # the assert lines
    code: str          # latest code from the coder
    feedback: str      # test errors from the tester ("" at the start)
    advice: str        # how to fix the code, from the critic ("" at the start)
    approved: bool
    rounds: int
