"""Domain schemas - Pydantic 模型"""

from pydantic import BaseModel, Field
from typing import Optional, Dict, Any


class BaseResponse(BaseModel):
    """基础响应模型"""

    code: int = 0
    message: str = "success"
    data: Optional[Dict[str, Any]] = None


# ---------------------------- 健康检测 ---------------------------
class HealthCheckResponse(BaseResponse):
    """健康检查响应模型"""

    pass


# ---------------------------- 语音播报 ---------------------------
class AudioPlayRequest(BaseModel):
    """语音请求创建模型"""

    id: int = Field(..., description="请求ID")
    reportType: int = Field(..., description="播报类型", ge=1, le=5)
    statusFlag: Optional[int] = Field(default=None, description="状态标志", ge=0, le=2)
    numericData: Optional[int] = Field(default=None, description="数值数据")
    description: Optional[str] = Field(default=None, description="文本描述")
    extendedData: Optional[Dict[str, Any]] = Field(default=None, description="扩展数据")


class AudioPlayResponse(BaseResponse):
    """语音请求响应模型"""

    pass


# ---------------------------- 音频状态 ---------------------------
class AudioStatusResponse(BaseResponse):
    pass


class Microphone(BaseModel):
    status: int = Field(..., description="麦克风状态")


class AudioStatusRequest(BaseModel):
    """音频状态请求模型"""

    microphone: Microphone = Field(..., description="麦克风状态")
