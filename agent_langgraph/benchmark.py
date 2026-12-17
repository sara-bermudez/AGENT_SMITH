"""Run the graph on the 5 MBPP tasks and compare it with the October benchmark (read only).

    uv run python -m agent_langgraph.benchmark

Same model, tasks, token limit and grader as October. Results: benchmark/results-langgraph/.
"""
import time
from statistics import mean

from dotenv import load_dotenv

from agent_langgraph.coder import SYSTEM_PROMPT
from agent_langgraph.graph import build_graph
from agent_langgraph.try_coder import load_state
from core.llm import LLMResponse
from core.llm_router import LLMRouter
from core.model_config import build_candidates, load_models_config
from core.models_public import MBPPTaskInput, SolutionOutput, StepMetrics
from make_report import BENCHMARK_DIR, DEFAULT_MOULINETTE, Run, cached_verdict, load_run, validate

MODEL = "qwen/qwen3.8-27b"
MODEL_FOLDER = "qwen__qwen3.8-27b"
TASKS_DIR = BENCHMARK_DIR / "tasks" / "mbpp"
OCTOBER_DIR = BENCHMARK_DIR / "results" / "mbpp"
GRAPH_DIR = BENCHMARK_DIR / "results-langgraph" / "mbpp" / "graph" / MODEL_FOLDER


class MeteredRouter:
    """The real router plus a notebook: writes down the metrics of every call."""

    def __init__(self, router: LLMRouter) -> None:
        self.router = router
        self.steps: list[StepMetrics] = []

    def generate(self, messages: list[dict[str, str]]) -> LLMResponse:
        reply = self.router.generate(messages)
        self.steps.append(StepMetrics(
            step=len(self.steps) + 1, input_tokens=reply.input_tokens,
            output_tokens=reply.output_tokens, request_time_ms=reply.request_time_ms,
            api_url=self.router.api_url, model_name=self.router.model_name,
            llm_output=reply.text, retries=reply.retries))
        return reply


def run_task(router: LLMRouter, task_id: str) -> Run:
    """Run the graph on one task, save the result and check it with the moulinette."""
    task_file = TASKS_DIR / f"{task_id}.json"
    meter = MeteredRouter(router)
    start = time.perf_counter()
    final = build_graph(meter).invoke(load_state(task_file))
    seconds = time.perf_counter() - start

    result = SolutionOutput(
        task_id=str(MBPPTaskInput.model_validate_json(task_file.read_text()).task_id),
        benchmark="mbpp", success=final["approved"], solution=final["code"],
        iterations=final["rounds"], total_requests=sum(1 + s.retries for s in meter.steps),
        total_input_tokens=sum(s.input_tokens for s in meter.steps),
        total_output_tokens=sum(s.output_tokens for s in meter.steps),
        total_time_seconds=seconds, steps=meter.steps, system_prompt=SYSTEM_PROMPT,
        error=None if final["approved"] else final["feedback"])
    GRAPH_DIR.mkdir(parents=True, exist_ok=True)
    result_file = GRAPH_DIR / f"{task_id}.json"
    result_file.write_text(result.model_dump_json(indent=2))
    return load_run(result_file, validate("mbpp", task_file, result_file, DEFAULT_MOULINETTE))


def print_row(name: str, runs: list[Run]) -> None:
    submitted = sum(run.submitted for run in runs)
    if any(run.correct is None for run in runs):
        correct = "not checked"                      # the moulinette could not run (is Docker open?)
    else:
        correct = f"{sum(run.correct for run in runs)}/{len(runs)}"
    print(f"| {name} | {submitted}/{len(runs)} | {correct} | {mean(r.iterations for r in runs):.1f} "
          f"| {mean(r.input_tokens for r in runs):,.0f} | {mean(r.output_tokens for r in runs):,.0f} "
          f"| {mean(r.seconds for r in runs):.1f} |")


def main() -> None:
    load_dotenv()
    candidates = [c for c in build_candidates(load_models_config()) if c.model == MODEL]
    router = LLMRouter(candidates, max_tokens=400)      # only this model: no fallback to another
    task_ids = sorted(path.stem for path in TASKS_DIR.glob("*.json"))

    graph_runs = []
    for task_id in task_ids:
        run = run_task(router, task_id)
        graph_runs.append(run)
        print(f"task {task_id}: correct={run.correct} rounds={run.iterations} requests={run.requests} "
              f"input={run.input_tokens} output={run.output_tokens} time={run.seconds:.1f}s")

    print("\n| Version | Submitted | Correct | Avg rounds | Avg input tokens | Avg output tokens | Avg time (s) |")
    print("|---|---|---|---|---|---|---|")
    for variant in ("tools", "no-tools"):
        files = [OCTOBER_DIR / variant / MODEL_FOLDER / f"{task_id}.json" for task_id in task_ids]
        print_row(f"My agent, {variant} (October)", [load_run(f, cached_verdict(f)) for f in files])
    print_row("LangGraph", graph_runs)


if __name__ == "__main__":                    # required: the sandbox starts a new Python process
    main()
