"""故障信息 API 端点。"""
from fastapi import APIRouter, Depends
from src.api.deps import get_robot_status_service
from src.application.services.robot_status_service import RobotStatusService

router = APIRouter()


@router.get("/fault_info")
async def get_fault_info(
    robot_status_service: RobotStatusService = Depends(get_robot_status_service),
):
    """获取故障信息。

    Returns:
        故障信息响应
    """
    # logger.info("收到故障信息请求")

    result = await robot_status_service.get_fault_info()

    return {"code": 0, "message": "", "data": result}
