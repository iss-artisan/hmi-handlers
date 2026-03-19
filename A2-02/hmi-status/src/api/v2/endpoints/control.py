"""控制 API 端点。"""
from fastapi import APIRouter, Depends
from src.api.deps import get_robot_status_service
from src.application.services.robot_status_service import RobotStatusService
from src.domain.schemas.control import ControlRequest


router = APIRouter()


@router.get("/control_status")
async def get_control_status(
    robot_status_service: RobotStatusService = Depends(get_robot_status_service),
):
    """获取控制状态。

    Returns:
        控制状态响应
    """

    result = await robot_status_service.get_control_status()

    return {"code": 0, "message": "", "data": result}


@router.post("/control_status")
async def set_control(
    request: ControlRequest,
    robot_status_service: RobotStatusService = Depends(get_robot_status_service),
):
    """设置控制值。

    Args:
        request: 包含要设置值的控制请求

    Returns:
        响应，包含成功状态
    """

    success = await robot_status_service.set_control_values(request.control)

    return {
        "code": 0,
        "message": "success",
        "data": success,
    }
