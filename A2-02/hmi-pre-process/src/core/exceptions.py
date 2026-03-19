from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from core.error_codes import ErrorDef, Errors


@dataclass
class AppError(Exception):
    error: ErrorDef
    detail: Optional[str] = None

    def __str__(self) -> str:
        if self.detail:
            return f"{self.error.message}: {self.detail}"
        return self.error.message


class BadRequest(AppError):
    def __init__(self, detail: Optional[str] = None):
        super().__init__(Errors.BAD_REQUEST, detail)


class NotFound(AppError):
    def __init__(self, detail: Optional[str] = None):
        super().__init__(Errors.NOT_FOUND, detail)


class InternalError(AppError):
    def __init__(self, detail: Optional[str] = None):
        super().__init__(Errors.INTERNAL, detail)
