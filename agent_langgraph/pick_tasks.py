"""Pick a fixed random sample of MBPP tasks from the moulinette data (same seed = same tasks).

    uv run python -m agent_langgraph.pick_tasks
"""
import json
import random

from core.models_public import MBPPTaskInput
from make_report import BENCHMARK_DIR, DEFAULT_MOULINETTE

DATA_FILE = DEFAULT_MOULINETTE / "moulinette" / "mbpp" / "data" / "sanitized_tasks.json"
OUT_DIR = BENCHMARK_DIR / "tasks" / "mbpp30"
SEED = 42
HOW_MANY = 30


def main() -> None:
    tasks = json.loads(DATA_FILE.read_text())
    used = {MBPPTaskInput.model_validate_json(p.read_text()).task_id
            for p in (BENCHMARK_DIR / "tasks" / "mbpp").glob("*.json")}    # the 5 October tasks
    pool = sorted((t for t in tasks if t["split"] == "test" and t["task_id"] not in used),
                  key=lambda t: t["task_id"])               # sorted: same order on every machine
    sample = random.Random(SEED).sample(pool, HOW_MANY)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for task in sample:
        clean = MBPPTaskInput.model_validate(task)          # keeps only the public fields (no solution)
        (OUT_DIR / f"{clean.task_id}.json").write_text(clean.model_dump_json(indent=2))
    print(f"{HOW_MANY} tasks (seed {SEED}) in {OUT_DIR}: {sorted(t['task_id'] for t in sample)}")


if __name__ == "__main__":
    main()
