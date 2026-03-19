from __future__ import annotations

from typing import Protocol

from src.domain.schemas import CapabilityPayload


class AsyncHttpGateway(Protocol):
    async def get_json(self, url: str, timeout: float) -> dict:
        ...

    async def post_json(self, url: str, payload: dict, timeout: float) -> dict:
        ...

    async def close(self) -> None:
        ...


class ProcessController(Protocol):
    def start_recording_process(self, topic: str, output_path: str):
        ...

    def is_process_running(self, process: object) -> bool:
        ...

    def stop_processes(self, processes: dict[str, object], timeout_seconds: int) -> None:
        ...


class CapabilityReporter(Protocol):
    async def start(self) -> None:
        ...

    async def stop(self) -> None:
        ...

    async def report_once(self, payload: CapabilityPayload) -> None:
        ...