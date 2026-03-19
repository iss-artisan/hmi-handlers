"""整合状态 Schema 模块。"""
from typing import List, Optional, Union
from pydantic import BaseModel, Field

from src.domain.schemas.joint_sensor import JointSensor
from src.domain.schemas.battery import BatteryInfo
from src.domain.schemas.vr_device import VRDevice
from src.domain.schemas.control import ControlItem


class ControlItemExtended(BaseModel):
    """扩展控制项模型（支持字符串值）。"""

    name: str = Field(..., description="控制项名称")
    value: Union[float, int, str] = Field(..., description="控制项值")


class CombinedStatusData(BaseModel):
    """整合状态数据模型。"""

    joint_sensors: Optional[List[JointSensor]] = Field(
        default=None, description="关节传感器列表", alias="jointSensors"
    )
    battery: Optional[BatteryInfo] = Field(default=None, description="电池信息", alias="battery")
    vr_device: Optional[VRDevice] = Field(default=None, description="VR 设备信息", alias="vrDevice")
    control: Optional[List[ControlItemExtended]] = Field(
        default=None, description="控制状态列表", alias="control"
    )

    class Config:
        """Pydantic config."""

        populate_by_name = True


class CombinedStatusResponse(BaseModel):
    """整合状态响应模型。"""

    code: int = Field(default=0, description="响应码")
    message: str = Field(default="", description="响应消息")
    data: Optional[CombinedStatusData] = Field(default=None, description="整合状态数据")

    class Config:
        """Pydantic config."""

        populate_by_name = True