"""Try the coder node alone, without a graph: uv run python -m agent_langgraph.try_coder"""
from pathlib import Path

from dotenv import load_dotenv

from agent_langgraph.coder import make_coder
from agent_langgraph.state import State
from core.llm_router import LLMRouter
from core.model_config import build_candidates, load_models_config
from core.models_public import MBPPTaskInput

TASK_FILE = Path(__file__).resolve().parent.parent / "benchmark/tasks/mbpp/2.json"


def load_state(path: Path) -> State:
    """Read one MBPP task file and fill the first tray."""
    task = MBPPTaskInput.model_validate_json(path.read_text())
    return State(
        task=f"{task.task_definition}\nSignature: {task.function_definition}",
        test_imports=task.test_imports,
        tests=task.test_list,
        code="",
        feedback="",
        advice="",
        approved=False,
        rounds=0,
    )


def main() -> None:
    load_dotenv()                        # first: put the API keys in the environment
    router = LLMRouter(build_candidates(load_models_config()), max_tokens=800)
    coder = make_coder(router)

    update = coder(load_state(TASK_FILE))        # a node is just a function: we call it
    print(f"model: {router.model_name}")
    print(f"rounds: {update['rounds']}")
    print(f"code:\n{update['code']}")


if __name__ == "__main__":
    main()
