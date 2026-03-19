from __future__ import annotations

from typing import Any, Dict, Generic, Optional, TypeVar

from pydantic import BaseModel, Field


T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    code: int = 0
    message: str = ""
    data: T = Field(default_factory=dict)  # 与既定协议保持兼容：默认 {}


class ModuleCapability(BaseModel):
    support: bool = True
    config: list[Any] = Field(default_factory=list)


class CapabilityPayload(BaseModel):
    handlerName: str
    host: str
    port: int
    baseUrl: str
    wsPort: Optional[int] = None
    wsBaseUrl: str = ""
    modules: Dict[str, ModuleCapability] = Field(default_factory=dict)


class CollectStartReq(BaseModel):
    episodeId: int
    localPath: str
    duration: int = 0
    countdown: int = 0


class CollectOverReq(BaseModel):
    episodeId: int


class MediaPreviewReq(BaseModel):
    action: str  # "start" | "stop"


class ServiceControlReq(BaseModel):
    action: str  # "restart"


class AgentRecordStatusInfo(BaseModel):
    collectStatus: int


class AgentRecordCollectInfo(BaseModel):
    beginTime: Optional[int] = None
    endTime: Optional[int] = None
    countdownEndTime: Optional[int] = None


class AgentRecordUpdateReq(BaseModel):
    episodeId: int
    statusInfo: AgentRecordStatusInfo
    collectInfo: Optional[AgentRecordCollectInfo] = None
    errorCode: Optional[int] = None
    errorMsg: Optional[str] = None

