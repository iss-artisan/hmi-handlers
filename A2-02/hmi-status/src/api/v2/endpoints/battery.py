"""电池状态 API 端点。"""
from fastapi import APIRouter, Depends
from src.api.deps import get_robot_status_service
from src.application.services.robot_status_service import RobotStatusService

router = APIRouter()


@router.get("/battery_status")
async def get_battery_status(
    robot_status_service: RobotStatusService = Depends(get_robot_status_service),
):
    """获取电池状态。

    Returns:
        电池状态响应
    """
    # logger.info("收到电池状态请求")

    result = await robot_status_service.get_battery_status()

    return {"code": 0, "message": "", "data": result}
