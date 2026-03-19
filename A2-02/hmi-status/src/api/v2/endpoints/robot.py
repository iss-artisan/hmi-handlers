"""机器人信息 API 端点。"""
from fastapi import APIRouter, Depends
from loguru import logger

from src.api.deps import get_robot_status_service
from src.application.services.robot_status_service import RobotStatusService


router = APIRouter()


@router.get("/robot_info")
async def get_robot_info(
    robot_status_service: RobotStatusService = Depends(get_robot_status_service),
):
    """获取机器人信息。

    Returns:
        机器人信息响应
    """
    # logger.info("收到机器人信息请求")

    result = await robot_status_service.get_robot_info()
    logger.info(f"收到机器人信息请求,响应：{result.robot_info}")
    return {"code": 0, "message": "", "data": result.robot_info}
