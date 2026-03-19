"""Handler registration schema module."""
from pydantic import BaseModel, Field
from typing import Dict

from src.domain.schemas.robot import RobotInfo


class ModuleConfig(BaseModel):
    """Module configuration for registration."""

    support: bool = Field(default=True, description="Whether this module is supported")
    config: list = Field(default_factory=list, description="Module configuration")


class HandlerRegistration(BaseModel):
    """Handler registration model for Agent."""

    handler_name: str = Field(..., description="Handler name", alias="handlerName")
    host: str = Field(..., description="Host", alias="host")
    port: int = Field(..., description="HTTP port")
    base_url: str = Field(..., description="Base URL", alias="baseUrl")
    robot_info: RobotInfo = Field(..., description="Robot information", alias="robotInfo")
    modules: Dict[str, ModuleConfig] = Field(..., description="Module configurations")

    class Config:
        """Pydantic config."""

        populate_by_name = True
