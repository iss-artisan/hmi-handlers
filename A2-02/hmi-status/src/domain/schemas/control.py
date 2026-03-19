"""Control schema module."""
from pydantic import BaseModel, Field
from typing import List, Union


class ControlItem(BaseModel):
    """Control item model."""

    name: str = Field(..., description="Control name")
    value: Union[float, int, str] = Field(..., description="Control value")


class ControlStatus(BaseModel):
    """Control status model."""

    control: List[ControlItem] = Field(..., description="List of control items")


class ControlRequest(BaseModel):
    """Control request model."""

    control: List[ControlItem] = Field(..., description="List of control items to set")
