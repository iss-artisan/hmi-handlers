import httpx


class HttpClient:
    def __init__(self) -> None:
        self._client = httpx.AsyncClient()

    async def get_json(self, url: str, timeout: float) -> dict:
        response = await self._client.get(url, timeout=timeout)
        response.raise_for_status()
        return response.json()

    async def post_json(self, url: str, payload: dict, timeout: float) -> dict:
        response = await self._client.post(url, json=payload, timeout=timeout)
        response.raise_for_status()
        if response.content:
            return response.json()
        return {}

    async def close(self) -> None:
        await self._client.aclose()
