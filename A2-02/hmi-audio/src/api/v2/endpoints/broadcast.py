"""
语音播报相关API
"""

from fastapi import APIRouter
from src.domain.schemas import (
    HealthCheckResponse,
    AudioPlayRequest,
    AudioPlayResponse,
    AudioStatusResponse,
    AudioStatusRequest,
)
from src.application import broadcast_use_case

router = APIRouter()


@router.get("/health_check", response_model=HealthCheckResponse, summary="健康检测")
async def health_check():
    """
    健康检查
    """
    result = await broadcast_use_case.health_check()
    return {"code": 0, "message": "success", "data": result}


@router.post("/audio_play", response_model=AudioPlayResponse, summary="语音播报")
async def audio_play(request: AudioPlayRequest):
    """
    语音播报
    """
    result = await broadcast_use_case.audio_play(request)
    return {"code": 0, "message": "success", "data": result}


@router.get("/audio_status", response_model=AudioStatusResponse, summary="获取音频状态")
async def audio_status():
    """
    获取音频状态
    """
    result = await broadcast_use_case.audio_status()
    return {"code": 0, "message": "success", "data": result}


@router.post("/audio_status", response_model=AudioStatusResponse, summary="设置音频状态")
async def set_audio_status(request: AudioStatusRequest):
    """
    设置音频状态
    """
    result = await broadcast_use_case.set_audio_status(request)
    return {"code": 0, "message": "success", "data": result}
