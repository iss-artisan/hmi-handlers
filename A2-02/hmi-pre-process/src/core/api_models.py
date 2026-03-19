from __future__ import annotations

from typing import Any, Generic, Optional, TypeVar

from pydantic import BaseModel


T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    code: int
    message: str = ""
    data: Optional[T] = None


class ErrorResponse(BaseModel):
    code: int
    message: str
    data: Any = None
