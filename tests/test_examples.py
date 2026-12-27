"""Run the example scripts as subprocesses."""

import subprocess
import sys
from pathlib import Path

import pytest

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
SCRIPTS = ["messages.py", "fts_search.py", "task_graph.py", "tool_cache.py"]


@pytest.mark.parametrize("script", SCRIPTS)
def test_example(script: str) -> None:
    completed = subprocess.run(
        [sys.executable, str(EXAMPLES / script)],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
