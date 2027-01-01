# Fast-CrewAI

**Rust-powered acceleration for CrewAI** - serde-based message serialization, SQLite FTS5 search with BM25 ranking, term-frequency memory search and dependency-aware task scheduling, with a one-line shim for existing CrewAI projects.

> **Status:** The shim does not currently speed up any CrewAI code path, on CrewAI 1.9.3 or on the latest release (1.15.54). It replaces classes in the CrewAI modules that define them, but CrewAI has already imported the originals elsewhere and keeps using them. CrewAI 1.10 also removed most of the classes it targets. The shim now says this at runtime with a `FastCrewAIShimWarning`, and `fast-crewai status` shows the details ([#2](https://github.com/neul-labs/fast-crewai/issues/2), [#4](https://github.com/neul-labs/fast-crewai/issues/4)). The Rust components work when you use them directly. Performance figures are being re-measured end to end on a current CrewAI release ([#3](https://github.com/neul-labs/fast-crewai/issues/3)).

[![CI](https://github.com/neul-labs/fast-crewai/workflows/CI/badge.svg)](https://github.com/neul-labs/fast-crewai/actions)
[![Compatibility](https://github.com/neul-labs/fast-crewai/workflows/CrewAI%20Compatibility%20Tests/badge.svg)](https://github.com/neul-labs/fast-crewai/blob/main/COMPATIBILITY.md)
[![PyPI](https://img.shields.io/pypi/v/fast-crewai.svg)](https://pypi.org/project/fast-crewai/)
[![Python 3.11-3.13](https://img.shields.io/badge/python-3.11--3.13-blue.svg)](https://www.python.org/downloads/)
[![Rust](https://img.shields.io/badge/rust-stable-orange.svg)](https://www.rust-lang.org/)

Built and maintained by [Neul Labs](https://www.neullabs.com) to bring production-ready acceleration to CrewAI workloads.

**Links:** [Website](https://fast-crewai.neullabs.com) · [Docs](https://docs.neullabs.com/fast-crewai) · [GitHub](https://github.com/neul-labs/fast-crewai)

## 🚀 Quick Start

Get your CrewAI code running faster in seconds:

```bash
# Install the acceleration layer (using uv - recommended)
uv add fast-crewai

# Or with pip
pip install fast-crewai

# Add one line to your existing CrewAI code
import fast_crewai.shim  # Add this before importing CrewAI
from crewai import Agent, Task, Crew  # Your existing code remains unchanged!
```

See the Status note above: today the shim imports cleanly but does not accelerate CrewAI. Use the components directly (see How It Works) for the Rust code paths.

### Check what the shim does on your CrewAI version

```bash
fast-crewai status --verbose
```

For bug reports and CI, `fast-crewai status --json` prints the fast-crewai version,
whether the Rust extension is loaded, its components and the shim status as one JSON
object, and `fast-crewai --version` prints the version. The four top-level keys are
stable; `components` and `shim` may gain keys.

or from Python:

```python
from fast_crewai.shim import get_shim_status

status = get_shim_status()
print(status["summary"])                 # plain-language summary
print(status["accelerated_components"])  # [] means nothing is accelerated
```

For each patch target, `status["patches"]` tells you whether the class exists in your CrewAI version, whether it was replaced, and which CrewAI modules still use the original class. When nothing is accelerated, importing the shim warns once with `FastCrewAIShimWarning`. Silence it with `warnings.filterwarnings("ignore", category=FastCrewAIShimWarning)` if you only use the components directly.

Measured with this release:

| CrewAI | Patch targets found | Replacements CrewAI uses | Accelerated components |
|--------|---------------------|--------------------------|------------------------|
| 1.9.3 | 9 of 9 | 0 | none |
| 1.15.54 (latest) | 3 of 9 (`Task`, `Crew`, `KickoffTaskOutputsSQLiteStorage`) | 0 | none |

## 🏎️ What Gets Faster

| Component | Performance Boost | What This Means |
|-----------|-------------------|-----------------|
| **Serialization** | 🚀 **serde JSON** | `AgentMessage` serialization in Rust (use directly; not patched into CrewAI) |
| **Tool Execution** | 🔧 **Use directly** | `AcceleratedToolExecutor` result caching and JSON validation; CrewAI's tool classes are not patched ([#38](https://github.com/neul-labs/fast-crewai/issues/38)) |
| **Database Search** | 🚀 **FTS5 + BM25** | Full-text search with BM25 relevance ranking |
| **Memory Storage** | ✅ **term-frequency search** | Semantic search using cosine similarity |
| **Task Execution** | ✅ **Dependency tracking** | Topological sort and parallel scheduling |

See [BENCHMARK.md](BENCHMARK.md) for detailed performance data.

## 🤝 How It Works

The shim uses **monkey patching**: `import fast_crewai.shim` replaces CrewAI classes (memory storage, SQLite storage) in the modules that define them. It does not patch CrewAI's tool classes ([#38](https://github.com/neul-labs/fast-crewai/issues/38)) or the deprecated `Task`/`Crew` wrappers.

That replacement does not reach the names CrewAI already imported, such as the memory classes `crewai.crew` uses, so CrewAI keeps running its own classes. `get_shim_status()` checks this for every patch target. Making the shim effective on current CrewAI is tracked in [#2](https://github.com/neul-labs/fast-crewai/issues/2).

To use the Rust code paths today, call the components directly:

```python
from fast_crewai import AcceleratedMemoryStorage, AcceleratedSQLiteWrapper, AgentMessage
```

Runnable scripts for each component are in [`examples/`](examples/):

- [`messages.py`](examples/messages.py): serialize messages one at a time and in batches
- [`fts_search.py`](examples/fts_search.py): full-text search with BM25 ranking
- [`task_graph.py`](examples/task_graph.py): run tasks in dependency order
- [`tool_cache.py`](examples/tool_cache.py): validate tool arguments and cache results

## 📦 Installation

### Get Started Quickly
```bash
# Using uv (recommended)
uv add fast-crewai

# Or with pip
pip install fast-crewai
```

### For Development
```bash
# Install uv if you haven't already
curl -LsSf https://astral.sh/uv/install.sh | sh

# Clone and setup
git clone https://github.com/neul-labs/fast-crewai.git
cd fast-crewai
uv sync --dev

# Build Rust extensions for maximum performance
uv run maturin develop --release
```

## 🧪 Testing & Verification

Verify Fast-CrewAI is working with these tests:

```bash
# Run all unit tests
make test

# Compare performance (with/without acceleration) - runs full CrewAI workflows
make test-comparison

# Run extensive performance tests (1000 iterations)
make test-comparison-extensive

# Full compatibility check with CrewAI
make test-compatibility

# Run internal benchmarks
make benchmark
```

The `test-comparison` command runs complete CrewAI workflows that engage all acceleration components:

- **Memory acceleration**: Through CrewAI's memory systems (RAG storage, short/long-term memory)
- **Database acceleration**: Through SQLite operations for memory persistence
- **Task execution**: Through CrewAI's task processing system (hooks enabled)

For example, a basic-workflow comparison from November 2025 (3 iterations, on a CrewAI release before the 1.10 memory rewrite) showed a 13% improvement:

```
==================================================
Workflow Type: basic
Iterations: 3
Baseline (without Fast-CrewAI): 27.88s
Accelerated (with Fast-CrewAI): 24.50s
Time Saved: 3.38s
Performance Improvement: 1.13x faster
Percent Improvement: 13.00%
==================================================
```

Memory- and database-heavy workflows exercise more of the Rust components. An end-to-end comparison on a current CrewAI release is tracked in [#3](https://github.com/neul-labs/fast-crewai/issues/3).

## ⚙️ Configuration

Fine-tune your acceleration with environment variables:

```bash
# Enable all acceleration (default)
export FAST_CREWAI_ACCELERATION=1

# Disable acceleration (for debugging)
export FAST_CREWAI_ACCELERATION=0

# Control specific components
export FAST_CREWAI_MEMORY=true    # Memory acceleration
export FAST_CREWAI_TOOLS=false    # AcceleratedToolExecutor Rust path
export FAST_CREWAI_DATABASE=true  # Database acceleration
```

## 📊 Performance Benchmarks

Component micro-benchmarks from December 2025 (fast-crewai 0.1.0) are in [BENCHMARK.md](BENCHMARK.md). They are being replaced by an end-to-end comparison of the same CrewAI workflow with and without fast-crewai on a current CrewAI release, with like-for-like micro-benchmarks and memory measured by RSS ([#3](https://github.com/neul-labs/fast-crewai/issues/3)).

### Key Features by Component

**Database (FTS5)**
- Full-text search with BM25 relevance ranking
- Automatic index synchronization via triggers
- Connection pooling for concurrent access

**Tool Executor**
- Result caching with TTL expiration
- Fast JSON validation using serde
- Execution statistics tracking

**Task Executor**
- Dependency tracking with topological sort
- Cycle detection for circular dependencies
- Parallel task scheduling via Tokio

**Serialization**
- serde-based JSON serialization

## 🛠️ Development & Testing

The project includes comprehensive tools for development and performance analysis:

```bash
# Run all tests
make test

# Run performance comparisons
make test-comparison                 # Quick comparison
make test-comparison-extensive      # 1000 iterations for detailed analysis

# Run compatibility tests
make test-compatibility             # Verify with latest CrewAI

# Run internal benchmarks
make benchmark                      # Test components in isolation
```

## 📚 Learn More

- **[Architecture](https://docs.neullabs.com/fast-crewai/contributing/architecture/)**: How the acceleration system works under the hood
- **[API Reference](https://docs.neullabs.com/fast-crewai/api/)**: Complete API documentation
- **[Configuration](https://docs.neullabs.com/fast-crewai/user-guide/configuration/)**: Fine-tuning Fast-CrewAI for your needs
- **[Performance](https://docs.neullabs.com/fast-crewai/user-guide/performance/)**: Detailed benchmarking and optimization
- **[Troubleshooting](https://docs.neullabs.com/fast-crewai/contributing/troubleshooting/)**: Common issues and solutions

For the full documentation, visit [docs.neullabs.com/fast-crewai](https://docs.neullabs.com/fast-crewai).

## 📋 Requirements & Compatibility

### Python Version Support

| Python Version | Status |
|----------------|--------|
| Python 3.11, 3.12, 3.13 | Supported by Fast-CrewAI 0.1.5 and later |
| Python 3.10 and earlier | Not supported by Fast-CrewAI 0.1.5 and later |

See [SUPPORT.md](SUPPORT.md) for the complete CrewAI/Python support matrix, 0.x versioning rules, Python end-of-life policy, and deprecation notice period.

### Dependencies

- **CrewAI**: `>=0.5.0,<1.10.0`; last passing compatibility run used 1.7.2 (January 2026). CrewAI 1.10+ is not yet supported by the shim, and on 1.9.3 the shim's replacements do not reach CrewAI either (see `fast-crewai status`) ([#2](https://github.com/neul-labs/fast-crewai/issues/2), [#4](https://github.com/neul-labs/fast-crewai/issues/4))
- **Rust toolchain**: Optional, for native extensions (provides maximum performance)
  - PyO3 0.23+ is used for Python-Rust bindings
  - Falls back to pure Python if Rust extensions aren't available

### Platform Support

| Platform | Status |
|----------|--------|
| Linux (x86_64) | ✅ Fully supported |
| macOS (x86_64) | ✅ Fully supported |
| macOS (ARM64/M1) | ✅ Fully supported |
| Windows (x86_64) | ✅ Supported |

## 🤝 Contributing

Contributions are welcome, from first-timers too.

- Pick a [good first issue](https://github.com/neul-labs/fast-crewai/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22) or a [help wanted](https://github.com/neul-labs/fast-crewai/issues?q=is%3Aissue+is%3Aopen+label%3A%22help+wanted%22) issue. Each one names the files involved and has a "Done when" checklist.
- Comment "I'd like to take this" to claim it, then open a pull request that says `Fixes #N`.
- Setup, test commands and review expectations are in [CONTRIBUTING.md](CONTRIBUTING.md). Questions go to [Discussions](https://github.com/neul-labs/fast-crewai/discussions).

## 📄 License

MIT License - see [LICENSE](LICENSE) file for details.

## 👥 Maintainers

- **Maintainer**: Neul Labs (<contact@neullabs.com>)
- **Website**: https://fast-crewai.neullabs.com

## 🔧 Support

- **Supported versions**: [CrewAI/Python support and deprecation policy](SUPPORT.md)
- **Release notes**: [CHANGELOG.md](CHANGELOG.md)
- **Issues**: [GitHub Issues](https://github.com/neul-labs/fast-crewai/issues)
- **Discussions**: [GitHub Discussions](https://github.com/neul-labs/fast-crewai/discussions)

Fast-CrewAI is in **active development**. Memory and database acceleration target CrewAI releases before 1.10; support for CrewAI's new memory system and Rust tool and task execution are in progress.

## Part of the Neul Labs toolchain

Fast-CrewAI is part of the Neul Labs accelerators family. Explore the rest of the toolchain from [Neul Labs](https://www.neullabs.com):

| Project | What it does |
|---------|--------------|
| [fast-litellm](https://fast-litellm.neullabs.com) | Drop-in Rust acceleration for LiteLLM. |
| [fast-langgraph](https://fast-langgraph.neullabs.com) | Rust accelerators for LangGraph — Rust-backed checkpointing, state updates and caching. |
| [fast-axolotl](https://fast-axolotl.neullabs.com) | Rust extensions for Axolotl fine-tuning — streaming data loading, hashing and packing. |
| [fastagentic](https://fastagentic.neullabs.com) | Build agents with any framework; ship them with FastAgentic. |
