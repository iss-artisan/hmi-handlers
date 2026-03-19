from __future__ import annotations

import asyncio

from fastapi import APIRouter, Depends

from api.v2.deps import get_orchestrator
from application.collect_orchestrator import CollectOrchestrator
from shared.schemas import ApiResponse, CollectOverReq, CollectStartReq


router = APIRouter()


@router.post("/collect_start", response_model=ApiResponse[dict])
async def collect_start(
    req: CollectStartReq, orchestrator: CollectOrchestrator = Depends(get_orchestrator)
) -> ApiResponse[dict]:
    """
    开始采集：Agent -> collector-handler
    - 立即响应
    - 后台异步：
      - 调用下游 mcap/camera 的 collect_start
      - 更新 agent 采集记录（采集中/时间戳）
      - 启动倒计时与总时长计时器（到点自动 stop）
    """
    asyncio.create_task(
        orchestrator.start_collect(
            episode_id=req.episodeId,
            local_path=req.localPath,
            countdown_s=req.countdown,
            duration_s=req.duration,
        )
    )
    return ApiResponse(data={})


@router.post("/collect_over", response_model=ApiResponse[dict])
async def collect_over(
    req: CollectOverReq, orchestrator: CollectOrchestrator = Depends(get_orchestrator)
) -> ApiResponse[dict]:
    """
    结束采集：Agent -> collector-handler
    - 立即响应
    - 后台幂等停止：
      - 若未开始/已结束：直接视为成功
      - 否则调用下游 collect_over，并更新 agent 为采集结束
    """
    asyncio.create_task(orchestrator.over_collect(episode_id=req.episodeId))
    return ApiResponse(data={})

