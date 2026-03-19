import asyncio
import os
import time
from typing import Dict, Optional, Set
from datetime import datetime
from loguru import logger

from postprocess.models.schemas import TaskStatus, VideoQuality
from postprocess.core.exceptions import (
    TaskNotFoundException,
    TaskAlreadyRunningException,
    TaskNotRunningException,
    InvalidVideoQualityException,
    PathNotFoundException
)
from postprocess.task.a2_02_task import handle_ad02_02_task
from postprocess.utils import err_util
from postprocess.utils.file_util import copy_data_directory, mk_dir
from postprocess.utils.http_util import report_task_result


class PostProcessService:
    """后处理服务"""

    def __init__(self):
        self.tasks: Dict[int, TaskStatus] = {}
        self.task_events: Dict[int, asyncio.Event] = {}  # 用于控制任务停止的事件
        self.running_tasks = 0
        self.max_concurrent_tasks = 10
        self.pending_tasks: Set[int] = set()  # 待处理任务队列
        self.task_futures: Dict[int, asyncio.Task] = {}  # 存储任务Future对象

    async def start_post_process(
            self,
            episode_id: int,
            local_path: str,
            cloud_path: str,
            video_quality: int
    ) -> TaskStatus:
        """开始后处理"""

        # 检查任务是否已存在
        if episode_id in self.tasks:
            task = self.tasks[episode_id]
            if task.status in ["running", "pending"]:
                raise TaskAlreadyRunningException(episode_id)

        # 检查并发任务数
        if self.running_tasks >= self.max_concurrent_tasks:
            # 将任务加入待处理队列
            task_status = TaskStatus(
                episode_id=episode_id,
                status="pending",
                start_time=datetime.now().isoformat(),
                video_quality=video_quality,
                local_path=local_path,
                cloud_path=cloud_path
            )
            self.tasks[episode_id] = task_status
            self.pending_tasks.add(episode_id)
            self.task_events[episode_id] = asyncio.Event()

            logger.info(f"任务进入等待队列: episode_id={episode_id}")
            return task_status

        # 验证视频质量
        if video_quality not in [q.value for q in VideoQuality]:
            raise InvalidVideoQualityException(video_quality)

        # 创建任务状态
        task_status = TaskStatus(
            episode_id=episode_id,
            status="running",
            start_time=datetime.now().isoformat(),
            video_quality=video_quality,
            local_path=local_path,
            cloud_path=cloud_path
        )

        # 保存任务状态
        self.tasks[episode_id] = task_status
        self.task_events[episode_id] = asyncio.Event()
        self.running_tasks += 1

        # 创建并启动任务
        task_future = asyncio.create_task(self._process_task(episode_id))
        self.task_futures[episode_id] = task_future

        # 添加任务完成回调
        task_future.add_done_callback(lambda f: self._on_task_completed(episode_id, f))

        logger.info(f"开始后处理任务: episode_id={episode_id}, quality={video_quality}")
        return task_status

    async def stop_post_process(self, episode_id: int) -> TaskStatus:
        """结束后处理 - 停止或丢弃任务"""

        # 检查任务是否存在
        if episode_id not in self.tasks:
            raise TaskNotFoundException(episode_id)

        task = self.tasks[episode_id]

        # 根据任务状态采取不同的处理方式
        if task.status == "pending":
            # 如果任务还在等待队列中，直接丢弃
            return self._discard_pending_task(episode_id)
        elif task.status == "running":
            # 如果任务正在运行，发送停止信号
            return await self._stop_running_task(episode_id)
        elif task.status in ["completed", "failed", "stopped"]:
            # 如果任务已经完成、失败或已停止，不需要额外处理
            raise TaskNotRunningException(episode_id)
        else:
            raise TaskNotRunningException(episode_id)

    def _discard_pending_task(self, episode_id: int) -> TaskStatus:
        """丢弃等待中的任务"""
        task = self.tasks[episode_id]
        task.status = "discarded"
        task.end_time = datetime.now().isoformat()

        # 从等待队列中移除
        if episode_id in self.pending_tasks:
            self.pending_tasks.remove(episode_id)

        # 清理事件
        if episode_id in self.task_events:
            del self.task_events[episode_id]

        logger.info(f"丢弃等待中的任务: episode_id={episode_id}")
        return task

    async def _stop_running_task(self, episode_id: int) -> TaskStatus:
        """停止正在运行的任务"""
        task = self.tasks[episode_id]

        # 标记任务为停止中
        task.status = "stopping"

        # 设置停止事件
        if episode_id in self.task_events:
            self.task_events[episode_id].set()

        # 等待任务实际停止（可配置超时时间）
        try:
            if episode_id in self.task_futures:
                # 等待任务完成或超时
                await asyncio.wait_for(
                    self.task_futures[episode_id],
                    timeout=30.0  # 30秒超时
                )
        except asyncio.TimeoutError:
            logger.warning(f"停止任务超时，强制取消: episode_id={episode_id}")
            # 强制取消任务
            if episode_id in self.task_futures:
                self.task_futures[episode_id].cancel()
        except Exception as e:
            logger.error(f"等待任务停止时出错: episode_id={episode_id}, error={str(e)}")

        # 更新任务状态
        task.status = "stopped"
        task.end_time = datetime.now().isoformat()

        logger.info(f"已停止运行中的任务: episode_id={episode_id}")
        return task

    async def get_task_status(self, episode_id: int) -> Optional[TaskStatus]:
        """获取任务状态"""
        return self.tasks.get(episode_id)

    def _on_task_completed(self, episode_id: int, future: asyncio.Future):
        """任务完成回调"""
        try:
            # 获取任务结果（如果有异常会在这里抛出）
            future.result()
        except asyncio.CancelledError:
            logger.info(f"任务被取消: episode_id={episode_id}")
        except Exception as e:
            logger.error(f"任务执行异常: episode_id={episode_id}, error={str(e)}")
        finally:
            # 清理资源
            self._cleanup_task_resources(episode_id)

    def _cleanup_task_resources(self, episode_id: int):
        """清理任务资源"""
        if episode_id in self.task_futures:
            del self.task_futures[episode_id]

        if episode_id in self.task_events:
            del self.task_events[episode_id]

        if episode_id in self.tasks:
            # 如果任务已完成、失败或停止，但还在字典中，清理它
            task = self.tasks[episode_id]
            if task.status in ["completed", "failed", "stopped", "discarded"]:
                del self.tasks[episode_id]
                self.running_tasks = max(0, self.running_tasks - 1)

                # 从等待队列中移除
                if episode_id in self.pending_tasks:
                    self.pending_tasks.remove(episode_id)

                # 如果有等待的任务，启动下一个
                asyncio.create_task(self._start_next_pending_task())

    async def _start_next_pending_task(self):
        """启动下一个等待中的任务"""
        if self.running_tasks < self.max_concurrent_tasks and self.pending_tasks:
            # 获取下一个等待的任务
            next_episode_id = next(iter(self.pending_tasks))

            if next_episode_id in self.tasks:
                task = self.tasks[next_episode_id]

                # 更新任务状态
                task.status = "running"
                self.running_tasks += 1
                self.pending_tasks.remove(next_episode_id)

                # 创建并启动任务
                task_future = asyncio.create_task(self._process_task(next_episode_id))
                self.task_futures[next_episode_id] = task_future
                task_future.add_done_callback(lambda f: self._on_task_completed(next_episode_id, f))

                logger.info(f"从等待队列启动任务: episode_id={next_episode_id}")

    async def _process_task(self, episode_id: int):
        """模拟后处理任务执行"""
        try:
            task = self.tasks.get(episode_id)
            if not task:
                return

            # 检查是否已被停止
            if self._is_task_stopped(episode_id):
                logger.info(f"任务在开始前已被停止: episode_id={episode_id}")
                return

            await report_task_result(episode_id, status=9)

            shucai_data_path = task.local_path + "/shucai"
            check_path = task.cloud_path + "/check"
            algorithm_path = task.cloud_path + "/algorithm"
            video_quality = task.video_quality

            # 定期检查停止信号
            if self._is_task_stopped(episode_id):
                logger.info(f"任务在执行中被停止: episode_id={episode_id}")
                return

            # 任务处理过程
            mk_dir(check_path)

            # 检查停止信号
            if self._is_task_stopped(episode_id):
                logger.info(f"任务在创建目录后被停止: episode_id={episode_id}")
                return

            # 1.3 copy directory to check_path and algorithm_path
            copy_data_directory(shucai_data_path, algorithm_path, "camera")

            # 检查停止信号
            if self._is_task_stopped(episode_id):
                logger.info(f"任务在复制目录后被停止: episode_id={episode_id}")
                return

            # 2.2 handle the data file
            logger.info(f"Handling the data file")
            res, err_msg = await handle_ad02_02_task(
                local_data_path=shucai_data_path,
                local_check_path=check_path,
                local_algorithm_path=algorithm_path,
                video_quality=video_quality
            )

            # 检查停止信号
            if self._is_task_stopped(episode_id):
                logger.info(f"任务在处理数据文件后被停止: episode_id={episode_id}")
                return

            # 4 update the data_process_info and episode table
            if res == "0":
                # 标记任务完成
                if task.status == "running":
                    task.status = "completed"
                    task.end_time = datetime.now().isoformat()
                    logger.info(f"任务完成: episode_id={episode_id}")
                # 上报任务完成
                await report_task_result(episode_id, status=11)
            else:
                logger.error(f"Handle data file failed, err_msg: {err_msg}")
                code, err_msg = err_util.get_error_simple(res, detail=err_msg)
                await report_task_result(episode_id, status=10, error_code=code, error_message=err_msg)

        except asyncio.CancelledError:
            # 任务被取消
            logger.info(f"任务被取消: episode_id={episode_id}")
            if episode_id in self.tasks:
                self.tasks[episode_id].status = "cancelled"
                self.tasks[episode_id].end_time = datetime.now().isoformat()
        except Exception as e:
            logger.error(f"任务处理异常: episode_id={episode_id}, error={str(e)}")
            if episode_id in self.tasks:
                self.tasks[episode_id].status = "failed"
                self.tasks[episode_id].error_message = str(e)
            code, err_msg = err_util.get_error_simple("07030005", detail=str(e))
            await report_task_result(episode_id, status=10, error_code=code, error_message=err_msg)
        finally:
            # 清理资源
            self._cleanup_task_resources(episode_id)

    def _is_task_stopped(self, episode_id: int) -> bool:
        """检查任务是否被停止"""
        if episode_id not in self.task_events:
            return False

        # 检查事件是否被设置（表示需要停止）
        if self.task_events[episode_id].is_set():
            return True

        # 检查任务状态
        if episode_id in self.tasks:
            task = self.tasks[episode_id]
            return task.status in ["stopping", "stopped", "cancelled", "discarded"]

        return False


# 创建全局服务实例
post_process_service = PostProcessService()