from __future__ import annotations

from fastapi import APIRouter

from api.v2.endpoints.health_check import router as health_router
from api.v2.endpoints.preprocess import router as preprocess_router


router = APIRouter()
router.include_router(health_router, tags=["health"])
router.include_router(preprocess_router, tags=["preprocess"])
