"""关节传感器 API 端点。"""
from fastapi import APIRouter, Depends
from src.api.deps import get_robot_status_service
from src.application.services.robot_status_service import RobotStatusService

router = APIRouter()


@router.get("/motor_status")
async def get_motor_status(
    robot_status_service: RobotStatusService = Depends(get_robot_status_service),
):
    """获取关节传感器（电机）状态。

    Returns:
        关节传感器响应
    """
    # logger.info("收到电机状态请求")

    result = await robot_status_service.get_joint_sensors()

    return {"code": 0, "message": "", "data": result}
