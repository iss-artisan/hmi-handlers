"""Health check schema module."""
from pydantic import BaseModel, Field
from typing import Dict, Any


class HealthCheckResponse(BaseModel):
    """Health check response model."""

    handler_name: str = Field(..., description="Handler name", alias="handlerName")
    host: str = Field(..., description="Host", alias="host")
    port: int = Field(..., description="HTTP port")
    base_url: str = Field(..., description="Base URL", alias="base_url")
    modules: Dict[str, Any] = Field(default_factory={}, description="Modules")

    class Config:
        """Pydantic config."""

        populate_by_name = True
