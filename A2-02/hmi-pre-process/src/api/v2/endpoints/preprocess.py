from __future__ import annotations

from loguru import logger
from fastapi import APIRouter

from core.api_models import ApiResponse
from api.v2.schemas.preprocess import EpisodeRequest, PreProcessStartRequest
from application import preprocess_service, preprocess_task_manager


router = APIRouter()


@router.post("/pre_process_start", response_model=ApiResponse[dict])
async def pre_process_start(body: PreProcessStartRequest):
    """
    Agent -> handler：开始预处理
    - 立即返回
    - 内部异步执行预处理
    """
    await preprocess_service.start_preprocess(body, preprocess_task_manager)
    return ApiResponse(code=0, message="", data={})


@router.post("/pre_process_stop", response_model=ApiResponse[dict])
async def pre_process_stop(body: EpisodeRequest):
    """
    Agent -> handler：停止预处理
    - 立即返回
    - 内部触发取消
    """
    try:
        await preprocess_task_manager.stop(episode_id=body.episodeId)
    except Exception as e:
        logger.error(f"停止预处理失败 episodeId={body.episodeId}: {e}")
        return ApiResponse(code=0, message="", data={})
    return ApiResponse(code=0, message="", data={})
