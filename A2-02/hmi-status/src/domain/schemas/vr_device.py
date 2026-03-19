"""VR device schema module."""
from typing import Optional
from pydantic import BaseModel, Field


class VRDevice(BaseModel):
    """VR device model."""

    error_code: Optional[str] = Field(default=None, description="Error code", alias="errorCode")


class VRDeviceResponse(BaseModel):
    """VR device response model."""

    vr_device: Optional[VRDevice] = Field(
        default=None, description="VR device information", alias="vrDevice"
    )
