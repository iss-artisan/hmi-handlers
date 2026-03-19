from __future__ import annotations

from fastapi import APIRouter

from api.v2.routes.capabilities import router as capabilities_router
from api.v2.routes.collect import router as collect_router
from api.v2.routes.health import router as health_router
from api.v2.routes.media import router as media_router


router = APIRouter()
router.include_router(capabilities_router)
router.include_router(health_router)
router.include_router(media_router)
router.include_router(collect_router)

