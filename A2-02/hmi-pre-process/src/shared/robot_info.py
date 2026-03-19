from __future__ import annotations

from functools import lru_cache
from typing import Any, Dict, Optional

from core.config import settings
from infrastructure.robot_info_client import RobotInfoClient


@lru_cache(maxsize=1)
def _client() -> RobotInfoClient:
    return RobotInfoClient(
        base_url=f"http://{settings.ROBOTINFO_HOST}:{settings.ROBOTINFO_PORT}{settings.ROBOTINFO_PATH}",
        timeout_seconds=settings.ROBOTINFO_TIMEOUT_SECONDS,
    )


def get_machine_type() -> Optional[str]:
    return _client().get_robot_info().machineType


def get_ee_type() -> Optional[str]:
    return _client().get_robot_info().endEffectorType


def get_machine_info() -> Dict[str, Any]:
    info = _client().get_robot_info()
    return {
        "machineType": info.machineType,
        "endEffectorType": info.endEffectorType,
        "aid": info.dn,
    }
