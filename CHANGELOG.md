# Changelog

All notable changes to Fast-CrewAI are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).
See the [supported-versions policy](SUPPORT.md) for the meaning of releases before
1.0 and the deprecation notice period.

## [Unreleased]

### Added

- Add runnable `examples/` scripts for the Rust components, with a test that runs
  each one with and without the Rust extension
  ([#119](https://github.com/neul-labs/fast-crewai/issues/119)).
- Add `fast-crewai --version` and `fast-crewai status --json`
  ([#75](https://github.com/neul-labs/fast-crewai/issues/75)).
- Add `AgentMessage.to_dict()` and `AgentMessage.from_dict()`, and compare
  messages by their five fields with `__eq__` (messages are unhashable, as
  the fields are mutable)
  ([#96](https://github.com/neul-labs/fast-crewai/issues/96)).
- Add this changelog and a supported-versions policy covering 0.x versioning,
  CrewAI and Python support, and deprecation notices ([#32](https://github.com/neul-labs/fast-crewai/issues/32)).
- Add an expanded MkDocs documentation site, contribution and security guides,
  a PyPI badge, and automated GitHub Release creation for tag pushes.
- Add `is_rust_available()` to report whether the native Rust extension is
  active and stop silently skipping Rust-path tests ([#18](https://github.com/neul-labs/fast-crewai/pull/18)).
- Add `fast_crewai.shim.get_shim_status()` and a shim section in `fast-crewai status`.
  They report the installed CrewAI version, whether it is in the supported range,
  which patch targets exist, and whether CrewAI actually uses each replacement
  ([#2](https://github.com/neul-labs/fast-crewai/issues/2)).
- Warn once with `FastCrewAIShimWarning` when the shim accelerates no CrewAI code
  path. This is the case on CrewAI 1.9.3 and 1.15.54
  ([#2](https://github.com/neul-labs/fast-crewai/issues/2)).
- Add Hypothesis property-based parity tests for Rust and Python memory search,
  memory listing, message serialization, and serializer output
  ([#26](https://github.com/neul-labs/fast-crewai/pull/26)).

### Changed

- Merge the two documentation trees: `documentation/docs/` is now the only source for the
  docs, and `docs/` keeps a single `README.md` that points at the published site and at
  `documentation/docs/` ([#122](https://github.com/neul-labs/fast-crewai/issues/122)).
- Remove unsupported SIMD and TF-IDF claims from the docs, stop the quick start and memory
  guide from saying the shim speeds up CrewAI itself, and correct the MkDocs site metadata
  ([#118](https://github.com/neul-labs/fast-crewai/issues/118)).
- `AcceleratedTaskExecutor.mark_started()`, `mark_completed()` and `mark_failed()` now raise `ValueError` for unknown task IDs on both the Rust and Python paths.
- Standardize Neul Labs project metadata, documentation links, and navigation.
- Clarify the README's CrewAI compatibility and performance claims.
- Run macOS test jobs on pushes and manual workflow dispatches rather than pull requests.

### Deprecated

- `AcceleratedTask` and `AcceleratedCrew` now emit `DeprecationWarning` on construction and are no longer installed by the shim ([#93](https://github.com/neul-labs/fast-crewai/issues/93)).
- `fast_crewai.tools.AcceleratedBaseTool` and `AcceleratedStructuredTool` now emit a
  `DeprecationWarning`. They only call CrewAI's own methods and will be removed in a
  future minor release ([#38](https://github.com/neul-labs/fast-crewai/issues/38)).

### Fixed

- `AcceleratedSQLiteWrapper.load_memories()` now reads through the Rust extension when
  it is in use, instead of always opening the file with Python's `sqlite3`. On Linux,
  mixing the two could crash the process if the database was in WAL mode
  ([#114](https://github.com/neul-labs/fast-crewai/issues/114)).
- `AcceleratedTaskExecutor` no longer raises `AttributeError` on the Rust path from
  `clear()`, `execute_task()` or a fallback to Python after a Rust error
  ([#67](https://github.com/neul-labs/fast-crewai/issues/67)).
- `AcceleratedTaskExecutor.execute_task` now waits for a free slot with an
  `asyncio.Semaphore` instead of raising `Exception("Maximum concurrent tasks limit
  reached")` when `max_concurrent_tasks` calls are already running
  ([#92](https://github.com/neul-labs/fast-crewai/issues/92)).
- `enable_acceleration(verbose=True)` no longer logs speed-up figures for patches
  CrewAI does not use; it logs the status summary instead
  ([#2](https://github.com/neul-labs/fast-crewai/issues/2)).
- Calling `enable_acceleration()` twice no longer replaces the saved original class
  with the patched one, so `disable_acceleration()` restores CrewAI's class.

- Stop patching CrewAI's `BaseTool` and `CrewStructuredTool` from the shim. The patch
  replaced `crewai.tools.base_tool.BaseTool`, which `from crewai.tools import BaseTool`
  never saw, and the replacement added no acceleration
  ([#38](https://github.com/neul-labs/fast-crewai/issues/38)).

- Treat SQL `LIKE` wildcards literally in Python memory search ([#13](https://github.com/neul-labs/fast-crewai/pull/13)).
- Return memory IDs as integers on the Rust path as well as the Python path ([#15](https://github.com/neul-labs/fast-crewai/pull/15)).
- Keep `AcceleratedSQLiteWrapper` on the Rust path after a failed statement. SQL errors
  are now raised as the extension reports them instead of being retried in Python, and
  parameters the extension does not support use Python for that call only
  ([#60](https://github.com/neul-labs/fast-crewai/issues/60)).
- Quote search terms before passing them to FTS5 `MATCH`, so punctuation and
  operator-like words do not cause syntax errors or change query meaning
  ([#16](https://github.com/neul-labs/fast-crewai/pull/16)).
- Report a missing task dependency by name instead of as a circular dependency
  in `get_execution_order()` ([#22](https://github.com/neul-labs/fast-crewai/pull/22)).
- Recognize pre-release and local CrewAI versions such as `1.9rc2` and `2.0b1` in
  `get_shim_status()["crewai_in_supported_range"]` instead of reporting `None`. This adds
  `packaging` as a dependency ([#73](https://github.com/neul-labs/fast-crewai/issues/73)).
- Match whole tokens for simple-word queries in Python memory search, aligning
  it with the Rust FTS5 path ([#28](https://github.com/neul-labs/fast-crewai/pull/28)).
- Stop the shim from adding its class to a CrewAI module that no longer defines the target
  class. `get_shim_status()` now reports such a patch as not applied
  ([#69](https://github.com/neul-labs/fast-crewai/issues/69)).
- Fold diacritics in simple-word Python memory searches to match FTS5
  `unicode61` behavior ([#29](https://github.com/neul-labs/fast-crewai/pull/29)).
- Measure the 1 MB memory value limit and the 10 MB `AgentMessage.from_json()` limit in
  UTF-8 bytes instead of characters, as their error messages say. Text with many non-ASCII
  characters reaches the limits earlier than before
  ([#52](https://github.com/neul-labs/fast-crewai/issues/52)).
- Restrict CrewAI to `>=0.5.0,<1.10.0` so installation does not select a release
  whose memory APIs the shim does not support ([#2](https://github.com/neul-labs/fast-crewai/issues/2)).
- Report the memory, tools, tasks and database components as available in
  `fast-crewai status` when the Rust extension is loaded
  ([#36](https://github.com/neul-labs/fast-crewai/issues/36)).
- Drop the oldest results when the Python tool cache is full, so it stays within
  `cache_max_size` even when no entry has expired
  ([#65](https://github.com/neul-labs/fast-crewai/issues/65)).
- Raise `ValueError` consistently when `AgentMessage.from_json()` gets malformed
  JSON, a non-object or an object missing required fields
  ([#95](https://github.com/neul-labs/fast-crewai/issues/95)).
- Report the same stats keys from the Rust and Python tool and task executors
  ([#88](https://github.com/neul-labs/fast-crewai/issues/88)).

## [0.1.5] - 2026-05-06

### Added

- Add the MkDocs documentation site with installation, usage, API, and contributor guides.
- Declare CrewAI as an explicit runtime dependency.
- Add bounded tool caches, expired-entry cleanup, and additional input validation.

### Changed

- Update GitHub Actions for Node.js 24 compatibility and migrate development
  dependencies to `dependency-groups.dev`.
- Target Python 3.11 with Black and improve shim logging and thread safety.
- Make the compatibility workflow non-blocking while its reliability is addressed.

### Fixed

- Shut down Tokio runtimes when task executors are dropped to prevent worker-thread leaks.
- Fix lint errors and duplicate-tag handling in the publish workflow.

### Removed

- Drop Python 3.9 and 3.10 support; Python 3.11 is now the minimum version.

### Security

- Upgrade PyO3 from 0.23.5 to 0.24.2 to address the `PyString::from_object` buffer overflow.
- Upgrade `rusqlite` to 0.39.0 and `r2d2_sqlite` to 0.33.0 to address the
  high-severity `libsqlite3-sys` array-index validation vulnerability.

## [0.1.4] - 2025-12-10

### Fixed

- Use an explicit Python interpreter in the package publishing workflow.
- Refresh the recorded CrewAI compatibility results.

## [0.1.3] - 2025-12-10

### Fixed

- Fix macOS package publishing and update the compatibility report.

## [0.1.2] - 2025-12-10

### Changed

- Update the package publishing workflow.

## [0.1.1] - 2025-12-10

### Changed

- Reissue the initial release; this tag points to the same source revision as 0.1.0.

## [0.1.0] - 2025-12-10

### Added

- Add Rust-backed memory storage, SQLite FTS5 search, tool-result caching,
  concurrent task scheduling, and message serialization, with Python fallbacks.
- Add the CrewAI acceleration shim, integration and compatibility tests,
  benchmarks, CI workflows, and initial documentation.

[Unreleased]: https://github.com/neul-labs/fast-crewai/compare/v0.1.5...HEAD
[0.1.5]: https://github.com/neul-labs/fast-crewai/compare/v0.1.4...v0.1.5
[0.1.4]: https://github.com/neul-labs/fast-crewai/compare/v0.1.3...v0.1.4
[0.1.3]: https://github.com/neul-labs/fast-crewai/compare/v0.1.2...v0.1.3
[0.1.2]: https://github.com/neul-labs/fast-crewai/compare/v0.1.1...v0.1.2
[0.1.1]: https://github.com/neul-labs/fast-crewai/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/neul-labs/fast-crewai/releases/tag/v0.1.0
