"""Run the whole graph on one MBPP task: uv run python -m agent_langgraph.try_graph 3"""
import sys

from dotenv import load_dotenv

from agent_langgraph.graph import build_graph
from agent_langgraph.try_coder import TASK_FILE, load_state
from core.llm_router import LLMRouter
from core.model_config import build_candidates, load_models_config


def main() -> None:
    task_id = sys.argv[1] if len(sys.argv) > 1 else "2"
    load_dotenv()
    router = LLMRouter(build_candidates(load_models_config()), max_tokens=800)
    app = build_graph(router)

    state = load_state(TASK_FILE.with_name(f"{task_id}.json"))
    print(f"Task {task_id}: {state['task']}\n")
    for step in app.stream(state, stream_mode="updates"):    # one step = {node name: its update}
        for node, update in step.items():
            print(f"--- {node} ---")
            for field, value in update.items():
                print(f"{field}: {value}")
            print()


if __name__ == "__main__":                    # required: the sandbox starts a new Python process
    main()
