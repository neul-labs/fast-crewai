"""
Tests for the ``fast-crewai`` console script (``fast_crewai.__main__``).

Every test goes through ``main()`` with ``sys.argv`` patched, so argument
parsing and dispatch are covered along with the output. None of them needs the
Rust extension: availability is patched where the output depends on it.
"""

import json
import re
import sys
import types
from pathlib import Path
from unittest.mock import Mock

import pytest

from fast_crewai import __main__ as cli
from fast_crewai import utils

COMPONENTS = ["memory", "tools", "tasks", "serialization", "database"]
ENV_KEYS = [f"FAST_CREWAI_{name.upper()}" for name in COMPONENTS]


@pytest.fixture
def run_cli(monkeypatch, capsys):
    """Run ``fast-crewai <args>`` in-process and return what it printed."""

    def run(*args):
        monkeypatch.setattr(sys, "argv", ["fast-crewai", *args])
        cli.main()
        return capsys.readouterr().out

    return run


def set_acceleration_available(monkeypatch, available):
    monkeypatch.setattr(utils, "HAS_ACCELERATION_IMPLEMENTATION", available)


def exported_classes():
    """The class names ``fast_crewai._core`` registers, read from its source."""
    source = Path(__file__).resolve().parents[1] / "src" / "lib.rs"
    return re.findall(r"add_class::<(\w+)>", source.read_text(encoding="utf-8"))


def install_stand_in_core(monkeypatch, class_names):
    """Make ``fast_crewai._core`` a module exporting exactly ``class_names``."""
    core = types.ModuleType("fast_crewai._core")
    for name in class_names:
        setattr(core, name, type(name, (), {}))
    monkeypatch.setitem(sys.modules, "fast_crewai._core", core)
    set_acceleration_available(monkeypatch, True)


class TestStatus:
    @pytest.mark.parametrize("available, answer", [(True, "Yes"), (False, "No")])
    def test_reports_availability(self, run_cli, monkeypatch, available, answer):
        set_acceleration_available(monkeypatch, available)

        out = run_cli("status")

        assert "CrewAI Accelerate Status" in out
        assert f"Acceleration Implementation Available: {answer}" in out
        assert "Environment Configuration:" not in out

    def test_lists_every_component_when_available(self, run_cli, monkeypatch):
        # Uses the real get_acceleration_status(), so a renamed key fails here.
        set_acceleration_available(monkeypatch, True)

        lines = run_cli("status").splitlines()

        start = lines.index("Components Available:") + 1
        end = lines.index("", start)
        listed = dict(line.strip().split(": ") for line in lines[start:end])
        assert sorted(listed) == sorted(COMPONENTS)
        assert set(listed.values()) <= {"Yes", "No"}

    def test_finds_every_component_the_extension_exports(self, run_cli, monkeypatch):
        install_stand_in_core(monkeypatch, exported_classes())

        out = run_cli("status")

        for component in COMPONENTS:
            assert f"  {component}: Yes" in out

    @pytest.mark.parametrize("missing", COMPONENTS)
    def test_reports_a_component_the_extension_lacks(self, run_cli, monkeypatch, missing):
        marker = {
            "memory": "Memory",
            "tools": "Tool",
            "tasks": "Task",
            "serialization": "Message",
            "database": "SQLite",
        }[missing]
        names = [name for name in exported_classes() if marker not in name]
        install_stand_in_core(monkeypatch, names)

        out = run_cli("status")

        for component in COMPONENTS:
            answer = "No" if component == missing else "Yes"
            assert f"  {component}: {answer}" in out

    def test_prints_each_component_state(self, run_cli, monkeypatch):
        set_acceleration_available(monkeypatch, True)
        components = {"memory": True, "tools": False}
        monkeypatch.setattr(
            cli, "get_acceleration_status", lambda: {"available": True, "components": components}
        )

        out = run_cli("status")

        assert "  memory: Yes" in out
        assert "  tools: No" in out

    def test_omits_components_when_unavailable(self, run_cli, monkeypatch):
        set_acceleration_available(monkeypatch, False)
        status = Mock()
        monkeypatch.setattr(cli, "get_acceleration_status", status)

        out = run_cli("status")

        assert "Components Available:" not in out
        status.assert_not_called()

    @pytest.mark.parametrize("flag", ["-v", "--verbose"])
    def test_verbose_adds_environment(self, run_cli, monkeypatch, flag):
        set_acceleration_available(monkeypatch, False)
        for key in ENV_KEYS:
            monkeypatch.setenv(key, "false")

        out = run_cli("status", flag)

        assert "Environment Configuration:" in out
        for key in ENV_KEYS:
            assert f"  {key}: false" in out
        assert "  rust_available: False" in out


class TestEnv:
    def test_shows_defaults(self, run_cli, monkeypatch):
        set_acceleration_available(monkeypatch, False)
        for key in ENV_KEYS:
            monkeypatch.delenv(key, raising=False)

        out = run_cli("env")

        assert "CrewAI Rust Integration Environment" in out
        for key in ENV_KEYS:
            assert f"{key}: auto" in out
        assert "rust_available: False" in out
        assert "All Related Environment Variables:" not in out

    def test_shows_configured_values(self, run_cli, monkeypatch):
        set_acceleration_available(monkeypatch, True)
        for key in ENV_KEYS:
            monkeypatch.setenv(key, "true")

        out = run_cli("env")

        for key in ENV_KEYS:
            assert f"{key}: true" in out
        assert "rust_available: True" in out

    @pytest.mark.parametrize("flag", ["-v", "--verbose"])
    def test_verbose_lists_only_related_variables(self, run_cli, monkeypatch, flag):
        monkeypatch.setattr(
            "os.environ",
            {"MY_CREW_SETTING": "one", "RUST_LOG": "debug", "UNRELATED_SETTING": "hidden"},
        )

        out = run_cli("env", flag)

        related = out.split("All Related Environment Variables:\n", 1)[1]
        assert related.splitlines() == ["  MY_CREW_SETTING: one", "  RUST_LOG: debug"]
        assert "UNRELATED_SETTING" not in out


class TestBench:
    results = {"memory": {"speedup": 2.5}, "tools": {"speedup": 1.5}}

    @pytest.fixture
    def run_benchmarks(self, monkeypatch):
        mock = Mock(return_value=self.results)
        monkeypatch.setattr(cli, "run_benchmarks", mock)
        return mock

    def test_default_output(self, run_cli, run_benchmarks):
        out = run_cli("bench")

        run_benchmarks.assert_called_once_with()
        assert "Running CrewAI Rust Integration Benchmarks..." in out
        assert "Detailed Results:" not in out

    @pytest.mark.parametrize("flag", ["-v", "--verbose"])
    def test_verbose_prints_results_as_json(self, run_cli, run_benchmarks, flag):
        out = run_cli("bench", flag)

        run_benchmarks.assert_called_once_with()
        details = out.split("Detailed Results:\n", 1)[1]
        assert json.loads(details) == self.results

    def test_exception_exits_with_code_1(self, run_cli, run_benchmarks, capsys):
        run_benchmarks.side_effect = RuntimeError("database is locked")

        with pytest.raises(SystemExit) as excinfo:
            run_cli("bench")

        assert excinfo.value.code == 1
        assert "Error running benchmarks: database is locked" in capsys.readouterr().out


class TestInfo:
    @pytest.mark.parametrize("flags", [(), ("-v",), ("--verbose",)])
    def test_prints_every_component(self, run_cli, flags):
        # Uses the real get_performance_improvements(), so a renamed key fails here.
        out = run_cli("info", *flags)

        improvements = utils.get_performance_improvements()
        assert sorted(improvements) == sorted(COMPONENTS)
        assert "CrewAI Rust Integration Performance Improvements" in out
        for component in COMPONENTS:
            info = improvements[component]
            assert (
                f"{component.capitalize()}:\n"
                f"  Expected Improvement: {info['improvement']}\n"
                f"  Description: {info['description']}\n"
            ) in out


class TestArguments:
    def test_unknown_command_exits_with_code_2(self, run_cli, capsys):
        with pytest.raises(SystemExit) as excinfo:
            run_cli("frobnicate")

        assert excinfo.value.code == 2
        assert "invalid choice: 'frobnicate'" in capsys.readouterr().err

    def test_missing_command_exits_with_code_2(self, run_cli, capsys):
        with pytest.raises(SystemExit) as excinfo:
            run_cli()

        assert excinfo.value.code == 2
        assert "required: command" in capsys.readouterr().err
