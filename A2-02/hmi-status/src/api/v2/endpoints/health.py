"""健康检查 API 端点。"""
from loguru import logger
from fastapi import APIRouter, Depends
from src.api.deps import get_health_check_service
from src.application.services.health_check_service import HealthCheckService


router = APIRouter()


@router.get("/health_check")
async def health_check(
    health_check_service: HealthCheckService = Depends(get_health_check_service),
):
    """健康检查端点。

    返回处理器健康状态和能力。

    Returns:
        健康检查响应
    """
    logger.info("收到健康检查请求")

    result = await health_check_service.check_health()

    return {"code": 0, "message": "", "data": result}
