from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any, Dict, Optional

from loguru import logger

from core.error_codes import Errors
from core.exceptions import AppError
from infrastructure.agent_client import AgentClient
from application.services.record_post_process import record_post_process
from api.v2.schemas.preprocess import PreProcessStartRequest
from domain.models.preprocess import PreprocessContext


class PreprocessService:
    def __init__(self, agent: AgentClient):
        self._agent = agent

    async def start_preprocess(
        self,
        body: PreProcessStartRequest,
        task_manager,
    ) -> None:
        """API 层调用的高阶入口：负责组装上下文并交给 TaskManager 管理。"""
        ctx = PreprocessContext(
            episode_id=body.episodeId,
            local_path=body.localPath,
            begin_time_ms=body.beginTime,
            end_time_ms=body.endTime,
            countdown_end_time_ms=body.countdownEndTime,
            task_id=body.taskId,
            job_id=body.jobId,
            text=body.text,
        )

        await task_manager.start(
            episode_id=ctx.episode_id,
            coro=lambda cancel_event: self.run_episode(
                ctx=ctx, cancel_event=cancel_event
            ),
        )

    async def run_episode(
        self,
        *,
        ctx: PreprocessContext,
        cancel_event: asyncio.Event,
    ) -> None:
        """
        预处理主流程：
        - 使用服务端下发上下文（不查 DB、不需要 uuid/episodeToken）
        - 执行 record_post_process（同步函数，放线程池）
        - 解析 meta_info.json 并回写 Agent（成功/失败）
        """
        record_path = ctx.local_path
        if not record_path:
            raise AppError(Errors.BAD_REQUEST, "localPath 为空")

        try:
            # 正式开始预处理前，先通知 agent：collect_status=5（例如：预处理中）
            await self._agent.update_record_status(
                episode_id=ctx.episode_id,
                collect_status=5,
            )
            logger.info(
                f"开始预处理 episodeId={ctx.episode_id}, "
                f"record_path={record_path}, "
                f"begin={ctx.begin_time_ms}, end={ctx.end_time_ms}, "
                f"countdown_end={ctx.countdown_end_time_ms}"
            )
            if cancel_event.is_set():
                raise asyncio.CancelledError()

            # record_post_process 是 CPU/IO 混合的同步逻辑，这里放到线程池避免阻塞事件循环
            logger.info(f"提交 record_post_process 到线程池执行, episodeId={ctx.episode_id}")
            await asyncio.to_thread(
                record_post_process,
                {
                    "episode_id": ctx.episode_id,
                    "local_path": ctx.local_path,
                    "begin_time_ms": ctx.begin_time_ms,
                    "end_time_ms": ctx.end_time_ms,
                    "countdown_end_time_ms": ctx.countdown_end_time_ms,
                    "task_id": ctx.task_id,
                    "job_id": ctx.job_id,
                    "text": ctx.text,
                },
            )

            preprocess_info = self._extract_preprocess_info(record_path)
            logger.info(
                f"预处理完成 episodeId={ctx.episode_id}, preprocessInfo={preprocess_info}"
            )
            await self._agent.update_record_status(
                episode_id=ctx.episode_id,
                collect_status=7,  # 7: 预处理成功（前端不展示）
                preprocess_info=preprocess_info,
            )
        except asyncio.CancelledError:
            # 停止预处理：这里按“失败”回写，errorMsg 标记为取消
            await self._agent.update_record_status(
                episode_id=ctx.episode_id,
                collect_status=6,
                error_code=Errors.TASK_NOT_RUNNING.code,
                error_msg="预处理被停止/取消",
            )
            raise
        except Exception as e:
            logger.exception(f"预处理失败 episodeId={ctx.episode_id}: {e}")
            preprocess_info = None
            if record_path:
                preprocess_info = self._extract_preprocess_info(
                    record_path, swallow=True
                )

            # 统一错误码，但对 AppError 使用更语义化的错误码和文案；
            # 对普通异常则落到 PREPROCESS_FAILED + 简短描述。
            if isinstance(e, AppError):
                error_code = e.error.code
                error_msg = e.error.message
            else:
                error_code = Errors.PREPROCESS_FAILED.code
                error_msg = Errors.PREPROCESS_FAILED.message

            await self._agent.update_record_status(
                episode_id=ctx.episode_id,
                collect_status=6,  # 6: 预处理失败（前端不展示）
                preprocess_info=preprocess_info,
                error_code=error_code,
                error_msg=error_msg,
            )
            raise

    def _extract_preprocess_info(
        self, record_path: str, swallow: bool = False
    ) -> Optional[Dict[str, Any]]:
        """
        从 meta_info.json 读取预处理结果字段，映射到 Agent 期望的 preprocessInfo：
        - fileSize: 字节
        - fpsCheck: 1通过/2失败
        - integrityCheck: 1通过/2失败
        """
        try:
            meta_path = Path(record_path) / "meta_info.json"
            meta = json.loads(meta_path.read_text(encoding="utf-8"))

            file_size = int(meta.get("file_size") or 0)
            integrity_ok = bool(meta.get("integrity", {}).get("integrity", False))
            fps_ok = bool(meta.get("fps", {}).get("integrity", False))

            return {
                "fileSize": file_size,
                "fpsCheck": 1 if fps_ok else 2,
                "integrityCheck": 1 if integrity_ok else 2,
            }
        except Exception:
            if swallow:
                return None
            raise
