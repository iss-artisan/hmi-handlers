from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Dict

from loguru import logger

from core.error_codes import Errors
from core.exceptions import AppError, NotFound


@dataclass
class TaskHandle:
    episode_id: int
    task: asyncio.Task
    cancel_event: asyncio.Event


class PreprocessTaskManager:
    """
    管理 episodeId 维度的预处理异步任务。
    """

    def __init__(self) -> None:
        self._tasks: Dict[int, TaskHandle] = {}
        self._lock = asyncio.Lock()

    async def start(self, *, episode_id: int, coro) -> None:
        async with self._lock:
            # 允许重复触发：如果已有同 episodeId 任务，先请求取消旧任务，再启动新任务
            existing = self._tasks.get(episode_id)
            if existing:
                existing.cancel_event.set()
                existing.task.cancel()

            cancel_event = asyncio.Event()
            task = asyncio.create_task(
                coro(cancel_event), name=f"preprocess:{episode_id}"
            )
            self._tasks[episode_id] = TaskHandle(
                episode_id=episode_id, task=task, cancel_event=cancel_event
            )

            def _cleanup(_t: asyncio.Task) -> None:
                try:
                    _t.result()
                except asyncio.CancelledError:
                    pass
                except Exception as e:
                    logger.exception(f"预处理任务异常 episodeId={episode_id}: {e}")
                asyncio.create_task(self._remove_if_match(episode_id, _t))

            task.add_done_callback(_cleanup)
            logger.info(f"已启动预处理任务 episodeId={episode_id}")

    async def stop(self, *, episode_id: int) -> None:
        async with self._lock:
            handle = self._tasks.get(episode_id)
            if not handle:
                raise AppError(Errors.TASK_NOT_RUNNING)

            handle.cancel_event.set()
            handle.task.cancel()
            logger.info(f"已请求停止预处理任务 episodeId={episode_id}")

    async def _remove_if_match(self, episode_id: int, task: asyncio.Task) -> None:
        async with self._lock:
            cur = self._tasks.get(episode_id)
            if cur and cur.task is task:
                self._tasks.pop(episode_id, None)

    async def get(self, *, episode_id: int) -> TaskHandle:
        async with self._lock:
            handle = self._tasks.get(episode_id)
            if not handle:
                raise NotFound(f"episodeId={episode_id}")
            return handle
