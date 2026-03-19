"""整合状态 API 端点。"""
from fastapi import APIRouter, Depends
from src.api.deps import get_robot_status_service
from src.application.services.robot_status_service import RobotStatusService

router = APIRouter()


@router.get("/configs")
async def get_combined_status(
    robot_status_service: RobotStatusService = Depends(get_robot_status_service),
):
    """获取整合状态（关节传感器 + 电池+VR+ 控制）。

    Returns:
        整合状态响应
    """

    result = await robot_status_service.get_combined_status()

    return {"code": 0, "message": "", "data": result}