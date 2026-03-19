from __future__ import annotations

import asyncio
import json
from typing import Any, Dict

from shared.schemas import CapabilityPayload, ModuleCapability


class CapabilityStore:
    """
    能力列表合并缓存（collector 内存态）。

    设计目的：
    - 下游（`hmi-acquire-mcap` / `hmi-acquire-camera`）会通过
      `POST /api/collector-handler/v2/capabilities` 上报自己的能力与服务信息；
    - collector 需要把两者的 `modules` 做合并后，再用于：
      - 对 Agent 定时上报能力（1s）
      - 健康检测接口返回（Agent -> collector）
    - 同时 collector 在调用下游接口（start/over/preview/restart）时，
      需要使用下游上报的 `host/port/baseUrl` 动态拼接 URL。

    注意：
    - 这里的缓存是进程内缓存，collector 重启后需要下游重新上报能力。
    """

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._payload_by_source: Dict[str, CapabilityPayload] = {}

    async def upsert_from_source(self, source: str, payload: CapabilityPayload) -> None:
        """
        保存/覆盖某个 source 的能力上报。

        - **source**: 通常使用下游的 `handlerName`，例如 `hmi-acquire-mcap`
        - **payload**: 下游上报的完整 CapabilityPayload（含 modules 和地址信息）
        """
        async with self._lock:
            self._payload_by_source[source] = payload

    async def get_source_payload(self, source: str) -> CapabilityPayload | None:
        """
        获取某个下游最近一次上报的 payload。

        常见用法：
        - 获取 `hmi-acquire-camera` 的 wsPort/wsBaseUrl（用于对外展示）
        - 获取 mcap/camera 的 host/port/baseUrl（用于下游调用拼 URL）
        """
        async with self._lock:
            return self._payload_by_source.get(source)

    async def merged_modules(self) -> Dict[str, ModuleCapability]:
        """
        合并所有 source 上报的 modules。

        合并规则：
        - **support**：逻辑 or（只要任意下游支持就视为支持）
        - **config**：列表拼接后去重（按 JSON 序列化结果去重）
        """
        async with self._lock:
            merged: Dict[str, ModuleCapability] = {}
            for _source, payload in self._payload_by_source.items():
                modules = payload.modules
                for name, cap in modules.items():
                    if name not in merged:
                        merged[name] = ModuleCapability(support=cap.support, config=list(cap.config))
                        continue
                    # 合并逻辑：support 取 or；config 做去重拼接
                    merged[name].support = merged[name].support or cap.support
                    merged[name].config = _dedup_json_like_list(merged[name].config + list(cap.config))
            return merged


def _dedup_json_like_list(items: list[Any]) -> list[Any]:
    """
    对 config 列表做去重，兼容元素为 dict/list/标量/任意可 JSON 化对象。

    - 优先使用 `json.dumps(sort_keys=True)` 作为去重 key
    - JSON 不可序列化时退化为 `str(it)`
    """
    seen: set[str] = set()
    out: list[Any] = []
    for it in items:
        try:
            key = json.dumps(it, ensure_ascii=False, sort_keys=True)
        except Exception:
            key = str(it)
        if key in seen:
            continue
        seen.add(key)
        out.append(it)
    return out

