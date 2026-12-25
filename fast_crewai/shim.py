"""
Bootstrap script to automatically shim fast-crewai components into CrewAI.
Usage:
    import crewai
    import fast_crewai.shim  # This automatically replaces components

Or:
    import crewai
    from fast_crewai.shim import enable_acceleration
    enable_acceleration()

To see what the shim changed on the installed CrewAI version:
    from fast_crewai.shim import get_shim_status
    print(get_shim_status()["summary"])
"""

import importlib
import logging
import sys
import threading
import warnings
from importlib import metadata
from typing import Any, Optional

from packaging.specifiers import SpecifierSet
from packaging.version import InvalidVersion, Version

# Configure module logger
_logger = logging.getLogger(__name__)

# Track original classes to allow restoration
_original_classes = {}
_original_classes_lock = threading.Lock()

# CrewAI range the shim was written for. Keep in step with pyproject.toml and SUPPORT.md.
SUPPORTED_CREWAI_RANGE = ">=0.5.0,<1.10.0"

# Components whose replacement classes do work of their own. The Task and Crew
# wrappers only call CrewAI's methods, so a task patch never counts as acceleration.
_ACCELERATING_COMPONENTS = ("memory", "database")

# One record per patch target from the last enable_acceleration() run.
_patch_records: dict = {}
_shim_enabled = False
_warned_inactive = False


class FastCrewAIShimWarning(UserWarning):
    """Warned once when the shim accelerates no CrewAI code path."""


def _record_patch(component: str, target: str, applied: bool) -> None:
    with _original_classes_lock:
        _patch_records[target] = {"component": component, "applied": applied}


def _monkey_patch_class(
    module_path: str, class_name: str, new_class: Any, component: str = "other"
) -> bool:
    """
    Replace a class in a module with a new implementation.

    Args:
        module_path: Path to the module (e.g., 'crewai.memory')
        class_name: Name of the class to replace
        new_class: New class implementation
        component: Component name used in get_shim_status()

    Returns:
        bool: True if successful, False otherwise
    """
    target = f"{module_path}.{class_name}"
    try:
        # Import the module
        if module_path in sys.modules:
            module = sys.modules[module_path]
        else:
            module = importlib.import_module(module_path)

        if not hasattr(module, class_name):
            _logger.debug(f"Class {class_name} not found in {module_path}")
            _record_patch(component, target, False)
            return False

        # Save the original class. A repeated call finds new_class already in
        # place and must not overwrite the saved original with it.
        original_class = getattr(module, class_name)
        with _original_classes_lock:
            if original_class is not new_class or target not in _original_classes:
                _original_classes[target] = original_class

        # Replace the class
        setattr(module, class_name, new_class)
        _record_patch(component, target, True)
        return True

    except ImportError as e:
        _logger.debug(f"Could not import module {module_path}: {e}")
    except Exception as e:
        _logger.warning(f"Unexpected error patching {module_path}.{class_name}: {e}")
    _record_patch(component, target, False)
    return False


def _installed_crewai_version() -> Optional[str]:
    try:
        return metadata.version("crewai")
    except metadata.PackageNotFoundError:
        return None


def _in_supported_range(version: Optional[str]) -> Optional[bool]:
    """Whether a CrewAI version is in SUPPORTED_CREWAI_RANGE. None when it cannot be parsed."""
    if version is None:
        return None
    try:
        parsed = Version(version)
    except InvalidVersion:
        return None
    return SpecifierSet(SUPPORTED_CREWAI_RANGE).contains(parsed, prereleases=True)


def _modules_still_using(original: Any) -> list:
    """Names of loaded crewai modules that still hold ``original`` under some name."""
    holders = []
    for name, module in list(sys.modules.items()):
        if module is None or not (name == "crewai" or name.startswith("crewai.")):
            continue
        try:
            values = list(vars(module).values())
        except TypeError:
            continue
        if any(value is original for value in values):
            holders.append(name)
    return sorted(holders)


def get_shim_status() -> dict:
    """
    Report what the shim changed on the installed CrewAI version.

    Replacing a class in the module that defines it does not change modules
    that imported the class earlier, such as ``crewai`` itself. Each patch is
    therefore checked for whether any loaded ``crewai`` module still holds the
    original class.

    Returns:
        dict with ``crewai_version``, ``crewai_in_supported_range``,
        ``supported_crewai_range``, ``enabled``, ``patches`` (one entry per
        target with ``component``, ``target``, ``applied``, ``reaches_crewai``
        and ``original_still_used_in``), ``accelerated_components`` and a
        plain-language ``summary``.
    """
    version = _installed_crewai_version()
    with _original_classes_lock:
        records = {target: dict(record) for target, record in _patch_records.items()}
        originals = dict(_original_classes)

    patches = []
    for target, record in records.items():
        still_used_in: list = []
        if record["applied"] and target in originals:
            still_used_in = _modules_still_using(originals[target])
        patches.append(
            {
                "component": record["component"],
                "target": target,
                "applied": record["applied"],
                "reaches_crewai": record["applied"] and not still_used_in,
                "original_still_used_in": still_used_in,
            }
        )

    accelerated = sorted(
        {
            patch["component"]
            for patch in patches
            if patch["reaches_crewai"] and patch["component"] in _ACCELERATING_COMPONENTS
        }
    )
    status = {
        "crewai_version": version,
        "crewai_in_supported_range": _in_supported_range(version),
        "supported_crewai_range": SUPPORTED_CREWAI_RANGE,
        "enabled": _shim_enabled,
        "patches": patches,
        "accelerated_components": accelerated,
    }
    status["summary"] = _summarize(status)
    return status


def _summarize(status: dict) -> str:
    version = status["crewai_version"]
    if version is None:
        return "fast-crewai shim: CrewAI is not installed, so nothing was patched."
    if not status["enabled"]:
        return "fast-crewai shim: not enabled. Import fast_crewai.shim to enable it."

    patches = status["patches"]
    applied = [p for p in patches if p["applied"]]
    reaching = [p for p in applied if p["reaches_crewai"]]
    parts = []
    if status["accelerated_components"]:
        parts.append(
            f"fast-crewai shim on CrewAI {version}: accelerating "
            + ", ".join(status["accelerated_components"])
            + "."
        )
    else:
        parts.append(f"fast-crewai shim on CrewAI {version}: no CrewAI code path is accelerated.")
    if status["crewai_in_supported_range"] is False:
        parts.append(
            f"CrewAI {version} is outside the supported range "
            f"{status['supported_crewai_range']}; CrewAI 1.10 removed most patch targets."
        )
    parts.append(
        f"{len(applied)} of {len(patches)} patch targets exist and were replaced; "
        f"{len(reaching)} of those reach the classes CrewAI uses."
    )
    if not status["accelerated_components"]:
        parts.append(
            "Use AcceleratedMemoryStorage, AcceleratedSQLiteWrapper or AgentMessage "
            "directly instead. Details: fast_crewai.shim.get_shim_status()."
        )
    return " ".join(parts)


def _patch_memory_components() -> tuple[int, int]:
    """Patch memory-related components."""
    patches_applied = 0
    patches_failed = 0

    try:
        from fast_crewai.memory import AcceleratedMemoryStorage

        # Patch main memory storage components with correct module paths
        memory_patches = [
            (
                "crewai.memory.storage.rag_storage",
                "RAGStorage",
                AcceleratedMemoryStorage,
            ),
            (
                "crewai.memory.short_term.short_term_memory",
                "ShortTermMemory",
                AcceleratedMemoryStorage,
            ),
            ("crewai.memory.memory", "Memory", AcceleratedMemoryStorage),
            (
                "crewai.memory.long_term.long_term_memory",
                "LongTermMemory",
                AcceleratedMemoryStorage,
            ),
            (
                "crewai.memory.entity.entity_memory",
                "EntityMemory",
                AcceleratedMemoryStorage,
            ),
        ]

        for module_path, class_name, new_class in memory_patches:
            if _monkey_patch_class(module_path, class_name, new_class, "memory"):
                patches_applied += 1
            else:
                patches_failed += 1

    except ImportError as e:
        _logger.debug(f"CrewAI memory modules not available: {e}")
        patches_failed += 1
    except Exception as e:
        _logger.warning(f"Memory component patching failed: {e}")
        patches_failed += 1

    return patches_applied, patches_failed


def _patch_task_components() -> tuple[int, int]:
    """
    Patch task-related components with dynamically inherited accelerated classes.

    Uses dynamic inheritance to create accelerated versions that properly inherit
    from CrewAI's Task and Crew classes.
    """
    patches_applied = 0
    patches_failed = 0

    try:
        from fast_crewai.tasks import AcceleratedCrew, AcceleratedTask

        # Only patch if the accelerated classes were successfully created
        if AcceleratedTask is not None:
            task_patches = [
                ("crewai.task", "Task", AcceleratedTask),
            ]

            for module_path, class_name, new_class in task_patches:
                if _monkey_patch_class(module_path, class_name, new_class, "tasks"):
                    patches_applied += 1
                else:
                    patches_failed += 1

        if AcceleratedCrew is not None:
            crew_patches = [
                ("crewai.crew", "Crew", AcceleratedCrew),
            ]

            for module_path, class_name, new_class in crew_patches:
                if _monkey_patch_class(module_path, class_name, new_class, "tasks"):
                    patches_applied += 1
                else:
                    patches_failed += 1

    except ImportError:
        # CrewAI not installed, skip patching
        pass
    except Exception as e:
        _logger.warning(f"Task component patching failed: {e}")
        patches_failed += 1

    return patches_applied, patches_failed


def _patch_database_components() -> tuple[int, int]:
    """Patch database-related components."""
    patches_applied = 0
    patches_failed = 0

    try:
        from fast_crewai.database import AcceleratedSQLiteWrapper

        # Patch database components with correct class names
        database_patches = [
            (
                "crewai.memory.storage.ltm_sqlite_storage",
                "LTMSQLiteStorage",
                AcceleratedSQLiteWrapper,
            ),
            (
                "crewai.memory.storage.kickoff_task_outputs_storage",
                "KickoffTaskOutputsSQLiteStorage",
                AcceleratedSQLiteWrapper,
            ),
        ]

        for module_path, class_name, new_class in database_patches:
            if _monkey_patch_class(module_path, class_name, new_class, "database"):
                patches_applied += 1
            else:
                patches_failed += 1

    except Exception as e:
        _logger.warning(f"Database component patching failed: {e}")
        patches_failed += 1

    return patches_applied, patches_failed


def _patch_serialization_components() -> tuple[int, int]:
    """
    Patch serialization-related components.

    Serialization acceleration is provided through the AgentMessage class
    which can be used directly for message serialization. We do not patch
    system-wide JSON functions (json.dumps/json.loads) to avoid compatibility
    issues across the entire CrewAI codebase.
    """
    patches_applied = 0
    patches_failed = 0

    return patches_applied, patches_failed


def enable_acceleration(verbose: bool = False) -> bool:
    """
    Monkey patch CrewAI components with accelerated equivalents.
    This function replaces CrewAI's core components with their accelerated counterparts.

    Args:
        verbose: Whether to print detailed information about patching

    Returns:
        bool: True if at least one patch target was replaced. That does not mean
        CrewAI uses the replacement; see get_shim_status().
    """
    global _shim_enabled
    try:
        with _original_classes_lock:
            _patch_records.clear()
        total_patches_applied = 0
        total_patches_failed = 0

        if verbose:
            _logger.info("Enabling acceleration for CrewAI...")

        # Patch each component type
        memory_applied, memory_failed = _patch_memory_components()
        total_patches_applied += memory_applied
        total_patches_failed += memory_failed

        # Tools are deliberately not patched. The old tool patch replaced
        # crewai.tools.base_tool.BaseTool, which `from crewai.tools import
        # BaseTool` never sees, and its methods only called CrewAI's own (#38).
        task_applied, task_failed = _patch_task_components()
        total_patches_applied += task_applied
        total_patches_failed += task_failed

        db_applied, db_failed = _patch_database_components()
        total_patches_applied += db_applied
        total_patches_failed += db_failed

        serialization_applied, serialization_failed = _patch_serialization_components()
        total_patches_applied += serialization_applied
        total_patches_failed += serialization_failed

        if verbose:
            _logger.info("Acceleration bootstrap completed!")
            _logger.info(
                "  - Memory patches applied: %d, failed: %d", memory_applied, memory_failed
            )
            _logger.info("  - Task patches applied: %d, failed: %d", task_applied, task_failed)
            _logger.info("  - Database patches applied: %d, failed: %d", db_applied, db_failed)
            _logger.info(
                "  - Serialization patches: %d (not yet implemented)", serialization_applied
            )
            _logger.info("  - Total patches applied: %d", total_patches_applied)
            _logger.info("  - Total patches failed: %d", total_patches_failed)

        _shim_enabled = True
        _report_status(verbose)

        return total_patches_applied > 0

    except ImportError as e:
        if verbose:
            _logger.warning("Acceleration components not available: %s", e)
        return False
    except Exception as e:
        _logger.warning("Failed to enable acceleration: %s", e)
        return False


def _report_status(verbose: bool) -> None:
    """Log the shim status, and warn once if no CrewAI code path is accelerated."""
    global _warned_inactive
    status = get_shim_status()
    if status["crewai_version"] is None:
        _logger.debug(status["summary"])
        return
    if verbose:
        _logger.info(status["summary"])
    if not status["accelerated_components"] and not _warned_inactive:
        _warned_inactive = True
        warnings.warn(status["summary"], FastCrewAIShimWarning, stacklevel=3)


def disable_acceleration() -> bool:
    """
    Restore original CrewAI components.

    Returns:
        bool: True if successful, False otherwise
    """
    try:
        restored = 0
        with _original_classes_lock:
            classes_to_restore = dict(_original_classes)
            _original_classes.clear()

        for full_path, original_class in classes_to_restore.items():
            try:
                module_path, class_name = full_path.rsplit(".", 1)
                if module_path in sys.modules:
                    module = sys.modules[module_path]
                    setattr(module, class_name, original_class)
                    restored += 1
            except (AttributeError, ValueError) as e:
                _logger.debug(f"Could not restore {full_path}: {e}")
            except Exception as e:
                _logger.warning(f"Unexpected error restoring {full_path}: {e}")

        global _shim_enabled
        with _original_classes_lock:
            _patch_records.clear()
        _shim_enabled = False

        _logger.info("Restored %d original classes", restored)
        return True

    except Exception as e:
        _logger.error("Failed to restore original classes: %s", e)
        return False


# Auto-enable when imported as a module (but not when run as main)
if __name__ != "__main__":
    enable_acceleration()
