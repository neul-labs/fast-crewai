def test_stats_keys_match_python_paths():
    from fast_crewai.tools import AcceleratedToolExecutor
    from fast_crewai.tasks import AcceleratedTaskExecutor

    tool = AcceleratedToolExecutor(use_rust=False)
    tool.execute_tool("demo", {"a": 1}, use_cache=True)
    assert set(tool.get_stats()) == {
        "total_executions",
        "cache_hits",
        "cache_misses",
        "validation_failures",
        "cache_hit_rate_percent",
    }

    tasks = AcceleratedTaskExecutor(use_rust=False)
    assert "total_execution_time_ms" in tasks.get_stats()
    assert set(tasks.get_stats()) == {
        "tasks_scheduled",
        "tasks_completed",
        "tasks_failed",
        "total_execution_time_ms",
    }
