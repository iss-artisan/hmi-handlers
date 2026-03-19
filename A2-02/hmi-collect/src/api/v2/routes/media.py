from __future__ import annotations

from fastapi import APIRouter, Depends

from api.v2.deps import get_clients
from api.v2.deps import get_capability_store
from application.capability_store import CapabilityStore
from infrastructure.http_clients import ExternalClients
from infrastructure.http_clients import join_url
from shared.schemas import ApiResponse, MediaPreviewReq, ServiceControlReq


router = APIRouter()

def _capability_base_url(host: str, port: int, base_url: str) -> str:
    """把下游能力上报里的 host/port/baseUrl 拼成 base url。"""
    return f"http://{host}:{port}{base_url}".rstrip("/")


@router.post("/service_control", response_model=ApiResponse[dict])
async def service_control(
    req: ServiceControlReq,
    clients: ExternalClients = Depends(get_clients),
    store: CapabilityStore = Depends(get_capability_store),
) -> ApiResponse[dict]:
    """
    相机重启：Agent -> collector-handler -> hmi-acquire-camera

    说明：
    - collector 不配置 camera 地址，完全依赖 camera 对 collector 的能力上报（host/port/baseUrl）
    - 若 camera 尚未上报，则直接返回成功（不阻塞 agent 调用）
    """
    if req.action == "restart":
        camera = await store.get_source_payload("hmi-acquire-camera")
        if camera:
            url = join_url(_capability_base_url(camera.host, camera.port, camera.baseUrl), "/camera")
            await clients.post_json(url, {"action": "restart"})
    return ApiResponse(data={})


@router.post("/media_preview", response_model=ApiResponse[dict])
async def media_preview(
    req: MediaPreviewReq,
    clients: ExternalClients = Depends(get_clients),
    store: CapabilityStore = Depends(get_capability_store),
) -> ApiResponse[dict]:
    """
    相机预览：Agent -> collector-handler -> hmi-acquire-camera

    - `action=start|stop` 透传给下游
    - 下游返回体若含 `data` 字段，则 collector 仅返回 `data`
    """
    camera = await store.get_source_payload("hmi-acquire-camera")
    if not camera:
        return ApiResponse(data={})

    url = join_url(_capability_base_url(camera.host, camera.port, camera.baseUrl), "/media_preview")
    j = await clients.post_json(url, {"action": req.action})
    if isinstance(j, dict) and "data" in j:
        return ApiResponse(data=j.get("data") or {})
    return ApiResponse(data=j or {})

