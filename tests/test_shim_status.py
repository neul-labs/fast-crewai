"""
Tests for get_shim_status(): what the shim changed and whether CrewAI uses it (#2).
"""

import sys
import types
import warnings

import pytest

from fast_crewai import shim


@pytest.fixture
def isolated_shim(monkeypatch):
    """Give the shim fresh bookkeeping so earlier patches do not leak in."""
    monkeypatch.setattr(shim, "_patch_records", {})
    monkeypatch.setattr(shim, "_original_classes", {})
    monkeypatch.setattr(shim, "_shim_enabled", True)
    return shim


@pytest.fixture
def fake_modules(monkeypatch):
    """A defining module and a module that imported the class from it."""

    class Original:
        pass

    class Replacement:
        pass

    defining = types.ModuleType("crewai.zz_fake_defining")
    defining.Thing = Original
    user = types.ModuleType("crewai.zz_fake_user")
    user.Thing = Original
    monkeypatch.setitem(sys.modules, defining.__name__, defining)
    monkeypatch.setitem(sys.modules, user.__name__, user)
    return defining, user, Original, Replacement


def _patch_for(status, target):
    return next(p for p in status["patches"] if p["target"] == target)


class TestReachesCrewai:
    def test_patch_that_misses_an_earlier_import_is_reported(self, isolated_shim, fake_modules):
        defining, user, original, replacement = fake_modules

        assert isolated_shim._monkey_patch_class(defining.__name__, "Thing", replacement, "memory")

        status = isolated_shim.get_shim_status()
        patch = _patch_for(status, "crewai.zz_fake_defining.Thing")
        assert patch["applied"] is True
        assert patch["reaches_crewai"] is False
        assert patch["original_still_used_in"] == ["crewai.zz_fake_user"]
        assert status["accelerated_components"] == []
        assert "no CrewAI code path is accelerated" in status["summary"]

    def test_patch_that_every_module_sees_counts_as_accelerated(self, isolated_shim, fake_modules):
        defining, user, original, replacement = fake_modules
        user.Thing = replacement

        isolated_shim._monkey_patch_class(defining.__name__, "Thing", replacement, "memory")

        status = isolated_shim.get_shim_status()
        assert _patch_for(status, "crewai.zz_fake_defining.Thing")["reaches_crewai"] is True
        assert status["accelerated_components"] == ["memory"]

    def test_task_wrappers_never_count_as_acceleration(self, isolated_shim, fake_modules):
        defining, user, original, replacement = fake_modules
        user.Thing = replacement

        isolated_shim._monkey_patch_class(defining.__name__, "Thing", replacement, "tasks")

        assert isolated_shim.get_shim_status()["accelerated_components"] == []

    def test_missing_target_is_recorded_as_not_applied(self, isolated_shim):
        assert not isolated_shim._monkey_patch_class(
            "crewai.zz_no_such_module", "Thing", object, "database"
        )

        patch = _patch_for(isolated_shim.get_shim_status(), "crewai.zz_no_such_module.Thing")
        assert patch["applied"] is False
        assert patch["reaches_crewai"] is False

    def test_repeated_patch_keeps_the_real_original(self, isolated_shim, fake_modules):
        defining, user, original, replacement = fake_modules

        isolated_shim._monkey_patch_class(defining.__name__, "Thing", replacement)
        isolated_shim._monkey_patch_class(defining.__name__, "Thing", replacement)

        assert isolated_shim._original_classes["crewai.zz_fake_defining.Thing"] is original


class TestMissingClass:
    """A module that exists but no longer has the class (#69)."""

    def test_missing_class_is_not_patched(self, isolated_shim, fake_modules):
        defining, user, original, replacement = fake_modules

        assert not isolated_shim._monkey_patch_class(defining.__name__, "Renamed", replacement)

        assert not hasattr(defining, "Renamed")
        assert isolated_shim._original_classes == {}
        patch = _patch_for(isolated_shim.get_shim_status(), "crewai.zz_fake_defining.Renamed")
        assert patch["applied"] is False
        assert patch["reaches_crewai"] is False

    def test_disabling_leaves_no_replacement_behind(self, isolated_shim, fake_modules):
        defining, user, original, replacement = fake_modules
        before = dict(vars(defining))

        isolated_shim._monkey_patch_class(defining.__name__, "Thing", replacement)
        isolated_shim._monkey_patch_class(defining.__name__, "Renamed", replacement)
        isolated_shim.disable_acceleration()

        assert vars(defining) == before


class TestVersionRange:
    @pytest.mark.parametrize(
        "version, expected",
        [
            ("0.5.0", True),
            ("1.7.2", True),
            ("1.9.3", True),
            ("1.10.0", False),
            ("1.15.54", False),
            ("2.0.0", False),
            ("0.4.9", False),
            ("1.9rc2", True),
            ("1.9.0rc1", True),
            ("1.9.3+local.1", True),
            ("1.10.0rc1", False),
            ("2.0b1", False),
            ("garbage", None),
            ("not-a-version", None),
            (None, None),
        ],
    )
    def test_in_supported_range(self, version, expected):
        assert shim._in_supported_range(version) is expected

    def test_summary_names_an_unsupported_version(self, isolated_shim, monkeypatch):
        monkeypatch.setattr(isolated_shim, "_installed_crewai_version", lambda: "1.15.54")

        summary = isolated_shim.get_shim_status()["summary"]

        assert "CrewAI 1.15.54 is outside the supported range >=0.5.0,<1.10.0" in summary

    def test_summary_when_not_installed(self, isolated_shim, monkeypatch):
        monkeypatch.setattr(isolated_shim, "_installed_crewai_version", lambda: None)

        status = isolated_shim.get_shim_status()

        assert status["crewai_in_supported_range"] is None
        assert "CrewAI is not installed" in status["summary"]


class TestWarning:
    def test_warns_once_when_nothing_is_accelerated(self, monkeypatch):
        pytest.importorskip("crewai")
        monkeypatch.setattr(shim, "_warned_inactive", False)

        def shim_warnings():
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                shim.enable_acceleration()
            return [w for w in caught if issubclass(w.category, shim.FastCrewAIShimWarning)]

        first = shim_warnings()
        second = shim_warnings()

        if shim.get_shim_status()["accelerated_components"]:
            assert first == []
        else:
            assert len(first) == 1
            assert "no CrewAI code path is accelerated" in str(first[0].message)
        assert second == []

    def test_status_after_real_enable(self):
        pytest.importorskip("crewai")
        shim.enable_acceleration()

        status = shim.get_shim_status()

        assert status["enabled"] is True
        assert status["crewai_version"]
        assert status["supported_crewai_range"] == shim.SUPPORTED_CREWAI_RANGE
        assert not any(p["target"].startswith("crewai.tools.") for p in status["patches"])
        for patch in status["patches"]:
            assert set(patch) == {
                "component",
                "target",
                "applied",
                "reaches_crewai",
                "original_still_used_in",
            }
