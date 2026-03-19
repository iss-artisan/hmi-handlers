from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional

import httpx
from loguru import logger


@dataclass(frozen=True)
class RobotInfo:
    """
    业务使用的机器人信息（做了字段归一化）。
    - machineType: categoryKey-productKey
    - endEffectorType: eeType
    """

    machineType: Optional[str]
    endEffectorType: Optional[str]
    deviceName: Optional[str] = None
    dn: Optional[str] = None
    mac: Optional[str] = None
    raw: Optional[Dict[str, Any]] = None


class RobotInfoClient:
    def __init__(self, base_url: str, timeout_seconds: float):
        self._base_url = base_url
        self._timeout = timeout_seconds
        self._client = httpx.Client(timeout=httpx.Timeout(self._timeout))

        self._cache: Optional[RobotInfo] = None

    def close(self) -> None:
        self._client.close()

    def get_robot_info(self) -> RobotInfo:
        """
        从本地服务获取机器人信息。
        说明：只在第一次请求时访问 HTTP，之后始终返回缓存结果。
        """
        if self._cache is not None:
            return self._cache

        url = self._base_url
        try:
            logger.info(f"获取 robotInfo URL: {url}")
            resp = self._client.get(url)
            resp.raise_for_status()
            payload = resp.json()
        except Exception as e:
            logger.warning(f"获取 robotInfo 失败: {e}")
            info = RobotInfo(machineType=None, endEffectorType=None, raw=None)
            self._cache = info
            return info

        if payload.get("code") != 200:
            logger.warning(f"robotInfo 返回非 200: {payload}")
            info = RobotInfo(machineType=None, endEffectorType=None, raw=payload)
            self._cache = info
            return info

        data = payload.get("data") or {}
        category_key = data.get("categoryKey")
        product_key = data.get("productKey")
        ee_type = data.get("eeType")

        machine_type = None
        if category_key is not None and product_key is not None:
            machine_type = f"{category_key}-{product_key}"

        info = RobotInfo(
            machineType=machine_type,
            endEffectorType=ee_type,
            deviceName=data.get("deviceName"),
            dn=data.get("dn"),
            mac=data.get("mac"),
            raw=data,
        )
        self._cache = info
        return info
