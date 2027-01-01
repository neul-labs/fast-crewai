"""Regression tests for explicit pytest marker selection."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        ([], {"test_plain", "test_native"}),
        (["-m", "rust_required"], {"test_native"}),
        (["-m", "rust_required or slow"], {"test_native"}),
        (
            ["-m", "integration or rust_required", "--run-slow"],
            {"test_native", "test_native_slow"},
        ),
        (["-m", "rust_required", "--run-slow"], {"test_native", "test_native_slow"}),
        (
            ["-m", "not slow and not integration and not performance"],
            {"test_plain", "test_native"},
        ),
        (
            ["--run-slow", "--run-integration", "--run-performance"],
            {
                "test_plain",
                "test_native",
                "test_native_slow",
                "test_slow",
                "test_integrated",
                "test_profile",
            },
        ),
    ],
)
def test_marker_collection(tmp_path: Path, args: list[str], expected: set[str]) -> None:
    """Run collection with the real conftest without loading the native extension."""
    shutil.copyfile(Path(__file__).with_name("conftest.py"), tmp_path / "conftest.py")
    (tmp_path / "test_sample.py").write_text(
        """import pytest

def test_plain():
    pass

@pytest.mark.rust_required
def test_native():
    pass

@pytest.mark.rust_required
@pytest.mark.slow
def test_native_slow():
    pass

@pytest.mark.slow
def test_slow():
    pass

@pytest.mark.integration
def test_integrated():
    pass

@pytest.mark.performance
def test_profile():
    pass
""",
        encoding="utf-8",
    )
    env = os.environ.copy()
    env.pop("PYTEST_ADDOPTS", None)
    env.pop("PYTEST_PLUGINS", None)
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", *args],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    collected = {
        line.split("::", 1)[1]
        for line in result.stdout.splitlines()
        if line.startswith("test_sample.py::")
    }
    assert collected == expected, result.stdout
