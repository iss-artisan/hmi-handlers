"""Joint sensor schema module."""
from pydantic import BaseModel, Field
from typing import List, Optional


class JointSensor(BaseModel):
    """Joint sensor model."""

    joint_name: str = Field(..., description="Joint name", alias="jointName")
    position: float = Field(..., description="Joint position", alias="position")
    temperature: float = Field(..., description="Motor temperature (°C)")
    error_code: int = Field(default=0, description="Error code", alias="errorCode")

    class Config:
        """Pydantic config."""

        populate_by_name = True


class JointSensorsResponse(BaseModel):
    """Joint sensors response model."""

    joint_sensors: Optional[List[JointSensor]] = Field(
        default=None, description="List of joint sensors", alias="jointSensors"
    )

    class Config:
        """Pydantic config."""

        populate_by_name = True
