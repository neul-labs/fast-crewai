import asyncio
from functools import partial


def test_execute_task_awaits_async_callables_and_sync_functions():
    from fast_crewai.tasks import AcceleratedTaskExecutor

    executor = AcceleratedTaskExecutor(use_rust=False)

    async def async_fn(value):
        return value + 1

    def sync_fn(value):
        return value + 2

    async def main():
        assert await executor.execute_task(async_fn, 1) == 2
        assert await executor.execute_task(sync_fn, 1) == 3
        assert await executor.execute_task(partial(async_fn, 1)) == 2

    asyncio.run(main())
