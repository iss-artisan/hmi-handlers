"""API v2 router - 版本 1 路由聚合"""

from fastapi import APIRouter
from src.api.v2.endpoints import broadcast


api_router = APIRouter()


api_router.include_router(broadcast.router, tags=["broadcast"])
