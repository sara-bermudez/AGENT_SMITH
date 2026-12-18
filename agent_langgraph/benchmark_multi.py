"""Multi-agent benchmark: a small coder + a stronger critic on the 5 MBPP tasks, compared with
Agent Smith (my agent) using the same small model.

    uv run python -m agent_langgraph.benchmark_multi                         # the 5 October tasks
    uv run python -m agent_langgraph.benchmark_multi --tasks mbpp30          # the 30 sampled tasks

Results: benchmark/results-langgraph/<tasks>/ (the October results are only read, never changed).
Runs already finished are skipped, so a stopped run can be launched again.
"""
import argparse
import json
import sys
import time
from dataclasses import asdict, dataclass

from dotenv import load_dotenv

from agent_langgraph.benchmark import MeteredRouter
from agent_langgraph.coder import SYSTEM_PROMPT
from agent_langgraph.graph import build_graph
from agent_langgraph.try_coder import load_state
from core.llm_router import LLMRouter, NoCandidateError
from core.model_config import build_candidates, load_models_config
from core.models_public import MBPPTaskInput, SolutionOutput, StepMetrics
from make_report import BENCHMARK_DIR, DEFAULT_MOULINETTE, cached_verdict, validate
from run_benchmark import ModelToRun, is_finished, run_one

CODER_MODEL = "nvidia/nemotron-3.5-lightning:free"     # small and cheap: it should fail sometimes
CRITIC_MODEL = "qwen/qwen3.8-27b"                      # stronger: it explains the errors
TASKS_DIR = BENCHMARK_DIR / "tasks" / "mbpp"            # changed by --tasks
OUT_DIR = BENCHMARK_DIR / "results-langgraph" / "mbpp"
OCTOBER_DIR = BENCHMARK_DIR / "results" / "mbpp" / "tools" / "qwen__qwen3.8-27b"
# Paid prices in $ per 1M tokens (input, output), from BENCHMARK_REPORT.md section 6.1
PRICES = {"nemotron-3.5-lightning": (0.025, 0.12), "qwen3.8-27b": (0.80, 4.00)}


@dataclass
class TaskResult:
    """One row of the per-task table."""
    task: str
    correct: bool | None           # moulinette verdict (None = could not validate)
    rounds: int                    # coder calls (Agent Smith: iterations)
    critic_calls: int
    input_tokens: int
    output_tokens: int
    cost: float                    # $ with the paid prices


def price_of(model_name: str) -> tuple[float, float]:
    """Paid price of a model: ('nvidia/nemotron-3.5-lightning:free' -> lightning prices)."""
    return next(price for key, price in PRICES.items() if key in model_name)


def cost_of(steps: list[StepMetrics]) -> float:
    """$ of the steps, each one with the price of the model that answered it."""
    total = 0.0
    for step in steps:
        input_price, output_price = price_of(step.model_name)
        total += (step.input_tokens * input_price + step.output_tokens * output_price) / 1_000_000
    return total


def router_for(model: str) -> LLMRouter:
    """A router with only this model (all its keys): no fallback to another model."""
    return LLMRouter([c for c in build_candidates(load_models_config()) if c.model == model],
                     max_tokens=400)


def folder(model: str) -> str:
    return ModelToRun("", model, "", None).folder


def run_graph(task_id: str, coder_router: LLMRouter, critic_router: LLMRouter) -> TaskResult:
    """Run the multi-agent graph on one task, save it and check it. Skipped if already done."""
    task_file = TASKS_DIR / f"{task_id}.json"
    result_file = OUT_DIR / "multi-agent" / folder(CODER_MODEL) / f"{task_id}.json"
    if is_finished(result_file):
        return read_result(task_id, result_file, has_critic=True)
    coder, critic = MeteredRouter(coder_router), MeteredRouter(critic_router)
    start = time.perf_counter()
    final = build_graph(coder, critic).invoke(load_state(task_file))
    seconds = time.perf_counter() - start

    steps = coder.steps + critic.steps
    result = SolutionOutput(
        task_id=str(MBPPTaskInput.model_validate_json(task_file.read_text()).task_id),
        benchmark="mbpp", success=final["approved"], solution=final["code"],
        iterations=final["rounds"], total_requests=sum(1 + s.retries for s in steps),
        total_input_tokens=sum(s.input_tokens for s in steps),
        total_output_tokens=sum(s.output_tokens for s in steps),
        total_time_seconds=seconds, steps=steps, system_prompt=SYSTEM_PROMPT,
        error=None if final["approved"] else final["feedback"])
    result_file.parent.mkdir(parents=True, exist_ok=True)
    result_file.write_text(result.model_dump_json(indent=2))
    return read_result(task_id, result_file, has_critic=True)


def read_result(task_id: str, result_file, has_critic: bool = False) -> TaskResult:
    """One saved run (multi-agent or Agent Smith) as a row of the table; validated if needed.

    Agent Smith has no critic, so its qwen calls are never counted as critic calls.
    """
    data = SolutionOutput.model_validate_json(result_file.read_text())
    correct = cached_verdict(result_file)
    if correct is None:
        correct = validate("mbpp", TASKS_DIR / f"{task_id}.json", result_file, DEFAULT_MOULINETTE)
    critic_calls = sum(CRITIC_MODEL in s.model_name for s in data.steps) if has_critic else 0
    return TaskResult(task_id, correct, data.iterations, critic_calls, data.total_input_tokens,
                      data.total_output_tokens, cost_of(data.steps))


def run_agent_smith(task_id: str) -> TaskResult:
    """Agent Smith (with tools) on one task, with the same small model. Skipped if already done."""
    result_file = OUT_DIR / "agent-smith" / folder(CODER_MODEL) / f"{task_id}.json"
    if not is_finished(result_file):
        model = ModelToRun("openrouter", CODER_MODEL, "https://openrouter.ai/api/v1",
                           "OPENROUTER_API_KEY")
        run_one("mbpp", model, TASKS_DIR / f"{task_id}.json", result_file, no_tools=False)
    if not is_finished(result_file):                  # the LLM was not available (daily limit?)
        raise NoCandidateError(f"Agent Smith could not run task {task_id} (see its stderr.log)")
    return read_result(task_id, result_file)


def summary_row(name: str, rows: list[TaskResult]) -> str:
    n = len(rows)
    if n == 0:
        return f"| {name} | no runs | | | | | |"
    correct = ("not checked" if any(r.correct is None for r in rows)
               else f"{sum(bool(r.correct) for r in rows)}/{n}")
    return (f"| {name} | {correct} | {sum(r.rounds for r in rows) / n:.1f} "
            f"| {sum(r.critic_calls for r in rows)} | {sum(r.input_tokens for r in rows) / n:,.0f} "
            f"| {sum(r.output_tokens for r in rows) / n:,.0f} "
            f"| ${sum(r.cost for r in rows) / n:.6f} |")


def main() -> None:
    global TASKS_DIR, OUT_DIR
    parser = argparse.ArgumentParser(description="Multi-agent graph vs Agent Smith on MBPP.")
    parser.add_argument("--tasks", default="mbpp", help="Folder in benchmark/tasks (default: mbpp)")
    tasks = parser.parse_args().tasks
    TASKS_DIR = BENCHMARK_DIR / "tasks" / tasks
    OUT_DIR = BENCHMARK_DIR / "results-langgraph" / tasks
    load_dotenv()
    coder_router, critic_router = router_for(CODER_MODEL), router_for(CRITIC_MODEL)
    task_ids = sorted((path.stem for path in TASKS_DIR.glob("*.json")), key=int)

    graph_rows, smith_rows, october_rows = [], [], []
    for task_id in task_ids:
        try:
            graph = run_graph(task_id, coder_router, critic_router)
            smith = run_agent_smith(task_id)
        except NoCandidateError as exc:               # e.g. daily quota used up: stop cleanly
            print(f"STOP at task {task_id}: {exc}\nLaunch the same command again later: "
                  "finished runs are skipped.", file=sys.stderr)
            break
        graph_rows.append(graph)
        smith_rows.append(smith)
        october_file = OCTOBER_DIR / f"{task_id}.json"
        if october_file.exists():                     # only the 5 October tasks have one
            october_rows.append(read_result(task_id, october_file))
        print(f"task {task_id}: graph correct={graph.correct} rounds={graph.rounds} "
              f"critic={graph.critic_calls} | smith correct={smith.correct} "
              f"iterations={smith.rounds}", flush=True)

    yes_no = {True: "✅", False: "❌", None: "?"}
    lines = [
        "# Multi-agent (LangGraph) vs Agent Smith on MBPP",
        "",
        f"Coder: `{CODER_MODEL}`. Critic: `{CRITIC_MODEL}`. Tasks: `benchmark/tasks/{tasks}` "
        f"({len(graph_rows)} of {len(task_ids)} done). Max 400 tokens per call,",
        "checked with the official grader. Cost = paid prices of BENCHMARK_REPORT.md (section 6.1).",
        "Generated by `agent_langgraph/benchmark_multi.py`.",
        "",
        "## Per task (multi-agent)",
        "",
        "| Task | Correct | Rounds | Critic calls | Input tokens | Output tokens | Cost |",
        "|---|---|---|---|---|---|---|",
    ] + [f"| {r.task} | {yes_no[r.correct]} | {r.rounds} | {r.critic_calls} | {r.input_tokens:,} "
         f"| {r.output_tokens:,} | ${r.cost:.6f} |" for r in graph_rows] + [
        "",
        "## Comparison (averages per task)",
        "",
        "| Version | Correct | Avg rounds / iterations | Critic calls (total) | Avg input tokens "
        "| Avg output tokens | Avg cost |",
        "|---|---|---|---|---|---|---|",
        summary_row("Multi-agent: lightning coder + qwen critic", graph_rows),
        summary_row("Agent Smith + lightning (same small model)", smith_rows),
    ] + ([summary_row("Agent Smith + qwen (October, tools)", october_rows)] if october_rows else [])
    report = "\n".join(lines) + "\n"
    (OUT_DIR / "MULTI_AGENT_RESULTS.md").write_text(report)
    (OUT_DIR / "multi_agent_summary.json").write_text(json.dumps(
        {"multi_agent": [asdict(r) for r in graph_rows],
         "agent_smith_lightning": [asdict(r) for r in smith_rows],
         "agent_smith_qwen_october": [asdict(r) for r in october_rows]}, indent=2))
    print("\n" + report)


if __name__ == "__main__":                    # required: the sandbox starts a new Python process
    main()
