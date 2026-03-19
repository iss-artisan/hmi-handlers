"""Battery schema module."""
from typing import Optional
from pydantic import BaseModel, Field


class BatteryInfo(BaseModel):
    """Battery information model."""

    state: Optional[str] = Field(default=None, description="Battery state")
    capacity: Optional[int] = Field(
        default=None, ge=0, le=100, description="Battery capacity percentage"
    )


class BatteryResponse(BaseModel):
    """Battery response model."""

    # 删除：battery: Optional[BatteryInfo] = Field(default={}, description="Battery information")
    battery: Optional[BatteryInfo] = Field(default=None, description="Battery information")
