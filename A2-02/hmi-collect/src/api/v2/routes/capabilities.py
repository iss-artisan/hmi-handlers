from __future__ import annotations

from fastapi import APIRouter, Depends
from loguru import logger

from api.v2.deps import get_capability_store
from application.capability_store import CapabilityStore
from shared.schemas import ApiResponse, CapabilityPayload


router = APIRouter()


@router.post("/capabilities", response_model=ApiResponse[dict])
async def receive_capabilities(
    payload: CapabilityPayload,
    store: CapabilityStore = Depends(get_capability_store),
) -> ApiResponse[dict]:
    """
    能力列表接收：
    - hmi-acquire-mcap / hmi-acquire-camera -> collector

    作用：
    - 缓存下游上报的能力与地址信息（host/port/baseUrl/wsPort/wsBaseUrl）
    - modules 将被合并后用于：
      - 对 Agent 定时上报
      - 健康检测返回
    - 下游地址信息将用于 collector 反向调用下游（start/over/preview/restart）
    """
    # logger.info(
    #     "下游上报能力: handlerName={}, host={}, port={}, baseUrl={}, wsPort={}, wsBaseUrl={}, modules={}",
    #     payload.handlerName,
    #     payload.host,
    #     payload.port,
    #     payload.baseUrl,
    #     payload.wsPort,
    #     payload.wsBaseUrl,
    #     payload.modules,
    # )
    # 以 handlerName 作为 source key
    await store.upsert_from_source(payload.handlerName, payload)
    return ApiResponse(data={})

