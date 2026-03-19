from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, field_validator

from src.domain.enums import RecordingStatus


class ModuleConfig(BaseModel):
    support: bool = True
    config: list[dict[str, Any]] = Field(default_factory=list)


class CameraInfo(BaseModel):
    config: str = ""
    cameraNames: list[str] = Field(default_factory=list)


class RobotInfo(BaseModel):
    # 这个结构同时用于录制流程和 Agent 能力上报。
    machineType: str
    endEffectorType: str
    aid: str = ""
    versionList: list[str] = Field(default_factory=list)
    cameraInfo: CameraInfo = Field(default_factory=CameraInfo)


class TopicEntry(BaseModel):
    # 代表一个具体的采集主题配置项，包含主题名称、ROS topic、是否必需、消息类型和描述等信息。
    name: str
    topic: str
    required: bool = True
    type: str | None = None
    description: str | None = None


class CollectStartRequest(BaseModel):
    # 采集开始请求结构，包含必要的参数和基本校验逻辑。
    episodeId: int
    localPath: str

    @field_validator("episodeId")
    @classmethod
    def validate_episode_id(cls, value: int) -> int:
        if value < 0:
            raise ValueError("episodeId 必须大于等于 0")
        return value

    @field_validator("localPath")
    @classmethod
    def validate_local_path(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("localPath 不能为空")
        return cleaned


class CollectOverRequest(BaseModel):
    # 采集结束请求结构，目前只包含 episodeId，后续可根据需要扩展。
    episodeId: int

    @field_validator("episodeId")
    @classmethod
    def validate_episode_id(cls, value: int) -> int:
        if value < 0:
            raise ValueError("episodeId 必须大于等于 0")
        return value


class RecordingTask(BaseModel):
    # 只保存当前活动录制任务，不做持久化。
    episodeId: int
    localPath: str
    machineType: str
    endEffectorType: str
    status: RecordingStatus
    processIds: dict[str, int] = Field(default_factory=dict)


class HealthCheckData(BaseModel):
    handlerName: str
    host: str
    port: int
    baseUrl: str
    wsPort: int | None = None
    wsBaseUrl: str = ""
    modules: dict[str, ModuleConfig]


class CapabilityPayload(BaseModel):
    handlerName: str
    host: str
    port: int
    baseUrl: str
    wsPort: int | None = None
    wsBaseUrl: str = ""
    modules: dict[str, ModuleConfig]


class ApiResponse(BaseModel):
    # 统一使用 code/message/data 结构，便于与 Agent 侧协议保持一致。
    code: int = 0
    message: str = ""
    data: dict[str, Any] | HealthCheckData = Field(default_factory=dict)
