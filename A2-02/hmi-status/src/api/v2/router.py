"""API v2 路由模块。"""
from fastapi import APIRouter

from src.api.v2.endpoints import health, joint_sensors, battery, vr, control, fault, robot, combined_status
from src.core.config import settings


router = APIRouter(prefix=settings.API_V2_PREFIX)

# 注册所有端点
router.include_router(health.router, tags=["health"])
router.include_router(joint_sensors.router, tags=["motor"])
router.include_router(battery.router, tags=["battery"])
router.include_router(vr.router, tags=["vr"])
router.include_router(control.router, tags=["control"])
router.include_router(fault.router, tags=["fault"])
router.include_router(robot.router, tags=["robot"])
router.include_router(combined_status.router, tags=["combined"])
