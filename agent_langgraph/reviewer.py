"""The reviewer node: runs the tests in the sandbox and writes the errors in the tray. No LLM."""
from agent_langgraph.state import State
from core.models_public import SandboxConfig
from core.sandbox import Sandbox
from mcp_tools_mbpp import SANDBOX_CONFIG_FILE, _run_one_test

# After these errors the sandbox restarts empty, so the next tests would fail for a false reason
RESTART_ERRORS = ("TimeoutError", "SandboxCrash")


def reviewer(state: State) -> dict:
    """Approve the code if every test passes; otherwise explain the errors in feedback."""
    if not state["code"]:
        return {"approved": False, "feedback": "Your reply had no Python code block."}

    sandbox = Sandbox(SandboxConfig.model_validate_json(SANDBOX_CONFIG_FILE.read_text()))
    try:
        output = sandbox.run("\n".join(state["test_imports"] + [state["code"]]))
        if not sandbox.last_run_ok:
            return {"approved": False, "feedback": f"The code could not run:\n{output}"}

        errors: list[str] = []
        for test in state["tests"]:
            ok, reason = _run_one_test(sandbox, test)
            if not ok:
                errors.append(f"FAILED: {test}\n  -> {reason}")
                if reason.startswith(RESTART_ERRORS):
                    break
        return {"approved": not errors, "feedback": "\n".join(errors)}
    finally:
        sandbox.close()                  # always stop the worker process
