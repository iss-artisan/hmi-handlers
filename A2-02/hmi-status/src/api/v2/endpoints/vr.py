"""VR 设备状态 API 端点。"""
from fastapi import APIRouter, Depends

from src.api.deps import get_robot_status_service
from src.application.services.robot_status_service import RobotStatusService


router = APIRouter()


@router.get("/vr_status")
async def get_vr_status(
    robot_status_service: RobotStatusService = Depends(get_robot_status_service),
):
    """获取 VR 设备状态。

    Returns:
        VR 设备响应
    """
    # logger.info("收到 VR 设备状态请求")

    result = await robot_status_service.get_vr_status()

    return {"code": 0, "message": "", "data": result}
