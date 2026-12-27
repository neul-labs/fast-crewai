#!/usr/bin/env python3
"""Register a small dependency graph and walk it."""

from fast_crewai import AcceleratedTaskExecutor


def main() -> None:
    executor = AcceleratedTaskExecutor()
    executor.register_task("fetch")
    executor.register_task("parse", ["fetch"])
    executor.register_task("report", ["parse"])

    print("order:", executor.get_execution_order())
    while True:
        ready = executor.get_ready_tasks()
        if not ready:
            break
        task_id = ready[0]
        print("running:", task_id)
        executor.mark_completed(task_id, "done")


if __name__ == "__main__":
    main()
