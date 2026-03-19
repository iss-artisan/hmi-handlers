from src.application.services import RecordingService
from src.domain.schemas import CollectOverRequest, CollectStartRequest


class CollectorUseCases:
    def __init__(self, recording_service: RecordingService) -> None:
        self._recording_service = recording_service

    async def health_check(self):
        # API 层只做协议适配，业务细节统一下沉到 RecordingService。
        return await self._recording_service.get_health_data()

    async def collect_start(self, request: CollectStartRequest) -> None:
        await self._recording_service.start_recording(request)

    async def collect_over(self, request: CollectOverRequest) -> None:
        await self._recording_service.stop_recording(request)

    async def capability_payload(self):
        return await self._recording_service.build_capability_payload()

    async def shutdown(self) -> None:
        await self._recording_service.stop_recording_if_needed()
