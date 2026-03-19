from __future__ import annotations

from fastapi import APIRouter, Depends

from api.v2.deps import get_capability_store
from application.capability_store import CapabilityStore
from core.config import settings
from shared.schemas import ApiResponse, CapabilityPayload


router = APIRouter()


@router.get("/health_check", response_model=ApiResponse[CapabilityPayload])
async def health_check(store: CapabilityStore = Depends(get_capability_store)) -> ApiResponse[CapabilityPayload]:
    """
    健康检测：Agent -> collector-handler

    返回内容规则：
    - modules：合并 mcap + camera 两者上报的 modules
    - wsPort/wsBaseUrl：以 camera 上报的 ws 信息为准（若未上报则为空）
    """
    modules = await store.merged_modules()
    camera = await store.get_source_payload("hmi-acquire-camera")
    payload = CapabilityPayload(
        handlerName=settings.handler_name,
        host="127.0.0.1" if settings.server.host == "0.0.0.0" else settings.server.host,
        port=settings.server.port,
        baseUrl=settings.api_prefix,
        wsPort=camera.wsPort if camera else None,
        wsBaseUrl=camera.wsBaseUrl if camera else "",
        modules=modules,
    )
    return ApiResponse(data=payload)

