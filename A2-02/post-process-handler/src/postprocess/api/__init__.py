from fastapi import APIRouter
from postprocess.api.v2 import post_process

api_router = APIRouter()

# 注册 v2 路由（前缀已在 main 里用 API_V2_PREFIX，这里不再加 /v2，避免 /v2/v2）
api_router.include_router(post_process.router, tags=["v2"])