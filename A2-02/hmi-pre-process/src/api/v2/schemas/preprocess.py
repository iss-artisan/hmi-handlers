from __future__ import annotations

from pydantic import BaseModel, Field


class EpisodeRequest(BaseModel):
    episodeId: int = Field(..., ge=0)


class PreProcessStartRequest(BaseModel):
    """
    开始预处理（服务端下发上下文，不再依赖 DB，不再需要 uuid/episodeToken）。
    """

    episodeId: int = Field(..., ge=0)
    localPath: str = Field(..., min_length=1)

    # 必填：毫秒时间戳
    beginTime: int = Field(..., ge=0)
    endTime: int = Field(..., ge=0)
    countdownEndTime: int = Field(..., ge=0)

    taskId: int = Field(..., ge=0)
    jobId: int = Field(..., ge=0)
    # 可选描述信息
    text: str | None = Field(default=None)
