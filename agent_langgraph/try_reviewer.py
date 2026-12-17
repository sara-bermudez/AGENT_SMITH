"""Try the reviewer node alone, without a graph: uv run python -m agent_langgraph.try_reviewer"""
from agent_langgraph.reviewer import reviewer
from agent_langgraph.try_coder import TASK_FILE, load_state

GOOD_CODE = """def similar_elements(test_tup1, test_tup2):
    return tuple(set(test_tup1) & set(test_tup2))"""

BROKEN_CODE = GOOD_CODE.replace("&", "|")     # | = all the elements, & = only the common ones


def main() -> None:
    for name, code in (("GOOD", GOOD_CODE), ("BROKEN", BROKEN_CODE)):
        state = load_state(TASK_FILE)
        state["code"] = code                  # we play the role of the coder
        update = reviewer(state)
        print(f"--- {name} code ---")
        print(f"approved: {update['approved']}")
        print(f"feedback:\n{update['feedback'] or '(empty)'}\n")


if __name__ == "__main__":                    # required: the sandbox starts a new Python process
    main()
