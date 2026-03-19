from fastapi import APIRouter

from src.api.v2.endpoints.collector import router as collector_router

api_router = APIRouter()
api_router.include_router(collector_router)
