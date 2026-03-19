"""Fault schema module."""
from pydantic import BaseModel, Field
from typing import List, Optional

from src.domain.enums.fault import FaultLevel


class FaultInfo(BaseModel):
    """Fault information model."""

    id: str = Field(..., description="Fault ID")
    fault_title: str = Field(..., description="Fault title", alias="faultTitle")
    fault_level: FaultLevel = Field(..., description="Fault level", alias="faultLevel")
    fault_code: str = Field(..., description="Fault code", alias="faultCode")
    fault_type: str = Field(..., description="Fault type", alias="faultType")
    fault_type_name: str = Field(..., description="Fault type name", alias="faultTypeName")
    fault_dictionary_id: int = Field(
        ..., description="Fault dictionary ID", alias="faultDictionaryId"
    )
    fault_description: str = Field(..., description="Fault description", alias="faultDescription")
    fault_handle: str = Field(..., description="Fault handling suggestion", alias="faultHandle")
    screen_display_txt: str = Field(
        ..., description="Screen display text", alias="screenDisplayTxt"
    )
    create_time: str = Field(..., description="Fault creation time", alias="createTime")
    start_time: str = Field(..., description="Fault start time", alias="startTime")
    update_time: str = Field(..., description="Fault update time", alias="updateTime")

    class Config:
        """Pydantic config."""

        populate_by_name = True


class FaultInfoResponse(BaseModel):
    """Fault info response model."""

    fault_info: Optional[List[FaultInfo]] = Field(
        default=None, description="List of fault information", alias="faultInfo"
    )

    class Config:
        """Pydantic config."""

        populate_by_name = True
