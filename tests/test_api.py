import pytest
from fastapi.testclient import TestClient

import api
import db
from core.model_config import load_models_config

MODEL = load_models_config().models[0].model


@pytest.fixture
def agent_calls(monkeypatch):
    """Replace the real agent with a fake one that only records each call."""
    calls = []
    monkeypatch.setattr(api, "run_agent", lambda *args: calls.append(args))
    return calls


@pytest.fixture
def client(tmp_path, monkeypatch, agent_calls):
    """A test client with its own empty database in a temporary folder."""
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")
    db.init_db()
    return TestClient(api.app)


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_models_lists_the_configured_models(client):
    response = client.get("/models")
    assert response.status_code == 200
    assert MODEL in [m["model"] for m in response.json()]


def test_create_run_saves_it_and_launches_the_agent(client, agent_calls):
    response = client.post("/runs", json={"task": "mbpp/2", "model": MODEL})
    assert response.status_code == 201
    assert response.json()["status"] == "pending"
    assert len(agent_calls) == 1


def test_created_run_can_be_read_back(client):
    run_id = client.post("/runs", json={"task": "mbpp/2", "model": MODEL}).json()["id"]
    response = client.get(f"/runs/{run_id}")
    assert response.status_code == 200
    assert response.json()["task"] == "mbpp/2"


def test_list_runs_newest_first(client):
    first = client.post("/runs", json={"task": "mbpp/2", "model": MODEL}).json()["id"]
    second = client.post("/runs", json={"task": "mbpp/2", "model": MODEL}).json()["id"]
    ids = [run["id"] for run in client.get("/runs").json()]
    assert ids == [second, first]


def test_missing_run_is_404(client):
    assert client.get("/runs/999").status_code == 404


def test_unknown_model_is_refused(client, agent_calls):
    response = client.post("/runs", json={"task": "mbpp/2", "model": "gpt-99"})
    assert response.status_code == 400
    assert agent_calls == []


@pytest.mark.parametrize("task", [
    "mbpp/999",
    "../../.env",
    "mbpp/../../../etc/passwd",
    "swebench/sympy__sympy-23534",
])
def test_bad_tasks_are_refused(client, agent_calls, task):
    response = client.post("/runs", json={"task": task, "model": MODEL})
    assert response.status_code == 400
    assert agent_calls == []


def test_missing_field_is_422(client):
    assert client.post("/runs", json={"task": "mbpp/2"}).status_code == 422
