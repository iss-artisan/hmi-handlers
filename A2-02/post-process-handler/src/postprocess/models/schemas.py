from pydantic import BaseModel, Field, validator
from typing import Optional, Dict, Any
from enum import IntEnum


class VideoQuality(IntEnum):
    """视频质量枚举"""
    LOSSLESS = 1  # 无损
    SUPER_HD = 2  # 超清
    HD = 3  # 高清
    SMOOTH = 4  # 流畅


class PostProcessStartRequest(BaseModel):
    """开始后处理请求模型"""
    episodeId: int = Field(..., gt=0, description="剧集ID，必须大于0")
    localPaths: str = Field(..., min_length=1, description="本地原始数据路径")
    cloudPaths: str = Field(..., min_length=1, description="后处理后存放的本地路径")
    videoQuality: int = Field(..., ge=1, le=4, description="视频质量: 1-无损, 2-超清, 3-高清, 4-流畅")

    @validator('videoQuality')
    def validate_video_quality(cls, v):
        if v not in [1, 2, 3, 4]:
            raise ValueError('视频质量必须是1-4之间的整数')
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "episodeId": 1,
                "localPath": "/data/shucai/1",
                "checkPath": "/data/check/1",
                "algorithmPath": "/data/algorithm/1",
                "videoQuality": 1
            }
        }


class PostProcessStopRequest(BaseModel):
    """结束后处理请求模型"""
    episodeId: int = Field(..., gt=0, description="剧集ID，必须大于0")

    class Config:
        json_schema_extra = {
            "example": {
                "episodeId": 1
            }
        }


class StandardResponse(BaseModel):
    """标准响应模型"""
    code: int = Field(default=0, description="响应码: 0-成功, 其他-失败")
    message: str = Field(default="", description="响应消息")
    data: Dict[str, Any] = Field(default_factory=dict, description="响应数据")

    class Config:
        json_schema_extra = {
            "example": {
                "code": 0,
                "message": "操作成功",
                "data": {}
            }
        }


class TaskStatus(BaseModel):
    """任务状态模型"""
    episode_id: int
    status: str
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    progress: float = 0.0
    error_message: Optional[str] = None
    video_quality: Optional[int] = None
    local_path: Optional[str] = None
    cloud_path: Optional[str] = None
