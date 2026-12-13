import json
import subprocess
import sys
import tempfile
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, HTTPException
from pydantic import BaseModel

import db
from core.model_config import load_models_config

TASKS_DIR = Path("benchmark/tasks").resolve()
AGENT_TIMEOUT_SECONDS = 600

app = FastAPI(title="Agent Smith API")
db.init_db()


class ModelInfo(BaseModel):
    provider: str
    model: str


class RunRequest(BaseModel):
    task: str
    model: str


class RunInfo(BaseModel):
    id: int
    task: str
    model: str
    status: str
    success: bool | None
    iterations: int | None
    error: str | None
    created_at: str


def find_task_file(task: str) -> Path:
    """Path of an MBPP task file; refuse anything outside benchmark/tasks."""
    if not task.startswith("mbpp/"):
        raise HTTPException(status_code=400, detail="only MBPP tasks are supported for now")
    path = (TASKS_DIR / f"{task}.json").resolve()
    if not path.is_relative_to(TASKS_DIR) or not path.is_file():
        raise HTTPException(status_code=400, detail=f"unknown task: {task}")
    return path


def run_agent(run_id: int, task_file: Path, model: str, provider_url: str, key_env: str) -> None:
    """Run the MBPP agent as a separate process and save its result."""
    db.mark_running(run_id)
    with tempfile.TemporaryDirectory() as tmp_dir:
        output = Path(tmp_dir) / "solution.json"
        command = [
            sys.executable, "-m", "agent_mbpp",
            "--task-file", str(task_file),
            "--output", str(output),
            "--model-name", model,
            "--provider-url", provider_url,
            "--api-key-env", key_env,
            "--no-fallback",
        ]
        try:
            finished = subprocess.run(command, capture_output=True, text=True,
                                      timeout=AGENT_TIMEOUT_SECONDS)
        except subprocess.TimeoutExpired:
            db.finish_run(run_id, "failed", None, None, "the agent took too long")
            return
        if not output.is_file():
            db.finish_run(run_id, "failed", None, None, finished.stderr[-500:] or "no result")
            return
        result = json.loads(output.read_text())
    db.finish_run(run_id, "done", result.get("success"), result.get("iterations"),
                  result.get("error"))


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/models")
def list_models() -> list[ModelInfo]:
    config = load_models_config()
    return [ModelInfo(provider=m.provider, model=m.model) for m in config.models]


@app.post("/runs", status_code=201)
def create_run(request: RunRequest, background_tasks: BackgroundTasks) -> RunInfo:
    config = load_models_config()
    entry = next((m for m in config.models if m.model == request.model), None)
    if entry is None:
        raise HTTPException(status_code=400, detail=f"unknown model: {request.model}")
    task_file = find_task_file(request.task)
    provider = config.providers[entry.provider]
    run_id = db.create_run(request.task, request.model)
    background_tasks.add_task(run_agent, run_id, task_file, entry.model,
                              provider.api_url, provider.api_key_envs[0])
    return db.get_run(run_id)


@app.get("/runs")
def list_runs() -> list[RunInfo]:
    return db.list_runs()


@app.get("/runs/{run_id}")
def get_run(run_id: int) -> RunInfo:
    run = db.get_run(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="run not found")
    return run