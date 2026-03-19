import json
import asyncio

import httpx

from infrastructure.agent_client import AgentClient


class _CaptureTransport(httpx.AsyncBaseTransport):
    def __init__(self):
        self.requests = []

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        body = request.content.decode() if request.content else ""
        self.requests.append(
            {
                "method": request.method,
                "url": str(request.url),
                "headers": dict(request.headers),
                "json": json.loads(body) if body else None,
            }
        )
        return httpx.Response(200, json={"code": 0, "message": "", "data": {}})


def test_capabilities_report_payload_shape():
    async def _run():
        transport = _CaptureTransport()
        base_url = "http://10.0.0.1:8080/api/agent/v2"
        client = httpx.AsyncClient(base_url=base_url, transport=transport)
        ac = AgentClient(base_url=base_url, timeout_seconds=3.0, client=client)
        await ac.report_capabilities()
        await ac.aclose()
        return transport

    transport = asyncio.run(_run())

    req = transport.requests[0]
    assert req["method"] == "POST"
    assert req["url"].endswith("/api/agent/v2/capabilities")
    # payload 内容在生产代码中由 settings 决定，这里只验证结构
    payload = req["json"]
    assert "handlerName" in payload
    assert "host" in payload
    assert "port" in payload
    assert "baseUrl" in payload
    assert "modules" in payload and "preProcess" in payload["modules"]


def test_record_status_payload_shape():
    async def _run():
        transport = _CaptureTransport()
        base_url = "http://10.0.0.1:8080/api/agent/v2"
        client = httpx.AsyncClient(base_url=base_url, transport=transport)
        ac = AgentClient(base_url=base_url, timeout_seconds=3.0, client=client)
        await ac.update_record_status(
            episode_id=1,
            collect_status=7,
            preprocess_info={"fileSize": 123, "fpsCheck": 1, "integrityCheck": 2},
            error_code=0x123,
            error_msg="x",
        )
        await ac.aclose()
        return transport

    transport = asyncio.run(_run())

    req = transport.requests[0]
    assert req["method"] == "PUT"
    assert req["url"].endswith("/api/agent/v2/record_task/status")
    payload = req["json"]
    assert payload["episodeId"] == 1
    assert payload["statusInfo"]["collectStatus"] == 7
    assert payload["preprocessInfo"]["fileSize"] == 123
    assert payload["errorCode"] == 0x123
    assert payload["errorMsg"] == "x"

