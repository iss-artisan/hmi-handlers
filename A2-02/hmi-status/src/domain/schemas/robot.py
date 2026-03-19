"""Robot info schema module."""
from pydantic import BaseModel, Field
from typing import List, Optional


class ModuleVersion(BaseModel):
    """Module version model."""

    module_name: str = Field(..., description="Module name", alias="moduleName")
    version: str = Field(..., description="Module version")

    class Config:
        """Pydantic config."""

        populate_by_name = True


class CameraInfo(BaseModel):
    """Camera information model."""

    config: str = Field(..., description="Camera configuration")
    camera_names: List[str] = Field(..., description="Camera names", alias="cameraNames")

    class Config:
        """Pydantic config."""

        populate_by_name = True


class RobotData(BaseModel):
    """ROS2 topic 中的机器人数据（仅 version_list 和 camera_info）。"""

    version_list: List[ModuleVersion] = Field(
        ..., description="List of module versions", alias="versionList"
    )
    camera_info: CameraInfo = Field(..., description="Camera information", alias="cameraInfo")

    class Config:
        """Pydantic config."""

        populate_by_name = True


class RobotInfo(BaseModel):
    """Robot information model."""

    version_list: Optional[List[ModuleVersion]] = Field(
        default=None, description="List of module versions", alias="versionList"
    )
    camera_info: Optional[CameraInfo] = Field(
        default=None, description="Camera information", alias="cameraInfo"
    )
    machine_type: Optional[str] = Field(
        default=None, description="Machine type", alias="machineType"
    )
    end_effector_type: Optional[str] = Field(
        default=None, description="End effector type", alias="endEffectorType"
    )
    aid: Optional[str] = Field(default=None, description="Robot SN")

    class Config:
        """Pydantic config."""

        populate_by_name = True


class RobotInfoResponse(BaseModel):
    """Robot info response model."""

    robot_info: RobotInfo = Field(..., description="Robot information", alias="robotInfo")

    class Config:
        """Pydantic config."""

        populate_by_name = True
