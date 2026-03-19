from fastapi import APIRouter, Request

from src.domain.schemas import ApiResponse, CollectOverRequest, CollectStartRequest

router = APIRouter()


# 健康检测接口，供 Agent 确认 handler 是否在线。
@router.get("/health_check", response_model=ApiResponse)
async def health_check(request: Request) -> ApiResponse:
    data = await request.app.state.use_cases.health_check()
    return ApiResponse(data=data)


# 开始采集接口，负责触发录制状态机从 IDLE 进入 RECORDING。
@router.post("/collect_start", response_model=ApiResponse)
async def collect_start(request: Request, payload: CollectStartRequest) -> ApiResponse:
    await request.app.state.use_cases.collect_start(payload)
    return ApiResponse(data={})


# 结束采集接口，按 episodeId 停止当前任务并清理进程状态。
@router.post("/collect_over", response_model=ApiResponse)
async def collect_over(request: Request, payload: CollectOverRequest) -> ApiResponse:
    await request.app.state.use_cases.collect_over(payload)
    return ApiResponse(data={})
