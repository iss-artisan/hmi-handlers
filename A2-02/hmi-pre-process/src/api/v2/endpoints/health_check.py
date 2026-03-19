from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Request

from core.api_models import ApiResponse
from core.config import settings


router = APIRouter()


@router.get("/health_check", response_model=ApiResponse[Dict[str, Any]])
async def health_check(request: Request):
    """
    Agent -> handler 健康检测：同步返回当前 handler 信息与模块能力。
    """
    data = {
        "handlerName": settings.HANDLER_NAME,
        "host": "127.0.0.1" if settings.HOST == "0.0.0.0" else settings.HOST,
        "port": settings.PORT,
        "baseUrl": settings.API_PREFIX,
        "modules": settings.MODULES,
    }
    return ApiResponse(code=0, message="", data=data)
