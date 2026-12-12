import sqlite3
from pathlib import Path

DB_PATH = Path("runs.db")


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with connect() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS runs (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                task        TEXT NOT NULL,
                model       TEXT NOT NULL,
                status      TEXT NOT NULL,
                success     INTEGER,
                iterations  INTEGER,
                error       TEXT,
                created_at  TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)


def create_run(task: str, model: str) -> int:
    with connect() as conn:
        cursor = conn.execute(
            "INSERT INTO runs (task, model, status) VALUES (?, ?, 'pending')",
            (task, model),
        )
        return cursor.lastrowid


def get_run(run_id: int) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    return dict(row) if row else None


def list_runs() -> list[dict]:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM runs ORDER BY id DESC").fetchall()
    return [dict(r) for r in rows]


def mark_running(run_id: int) -> None:
    with connect() as conn:
        conn.execute("UPDATE runs SET status = 'running' WHERE id = ?", (run_id,))


def finish_run(run_id: int, status: str, success: bool | None,
               iterations: int | None, error: str | None) -> None:
    with connect() as conn:
        conn.execute(
            "UPDATE runs SET status = ?, success = ?, iterations = ?, error = ? WHERE id = ?",
            (status, success, iterations, error, run_id),
        )


def mark_running(run_id: int) -> None:
    with connect() as conn:
        conn.execute("UPDATE runs SET status = 'running' WHERE id = ?", (run_id,))


def finish_run(run_id: int, status: str, success: bool | None,
               iterations: int | None, error: str | None) -> None:
    with connect() as conn:
        conn.execute(
            "UPDATE runs SET status = ?, success = ?, iterations = ?, error = ? WHERE id = ?",
            (status, success, iterations, error, run_id),
        )