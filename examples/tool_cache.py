#!/usr/bin/env python3
"""Validate tool arguments and show cache hits in get_stats()."""

from fast_crewai import AcceleratedToolExecutor


def main() -> None:
    executor = AcceleratedToolExecutor()
    print("valid JSON:", executor.validate_args({"query": "weather"}))
    first = executor.execute_tool("search", {"query": "weather"})
    second = executor.execute_tool("search", {"query": "weather"})
    print("first:", first)
    print("cached equal:", first == second)
    print("stats:", executor.get_stats())


if __name__ == "__main__":
    main()
