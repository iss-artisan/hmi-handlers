"""HTTP client - HTTP客户端"""

import asyncio
import aiohttp
import json
from typing import Optional
from loguru import logger

from src.application.interfaces.external_services import IHttpServiceClient
from src.core.exceptions import AppException
from src.core.error_codes import VoiceErrors


class HttpServiceClient(IHttpServiceClient):
    """HTTP服务客户端实现"""

    def __init__(self):
        self.timeout = 30
        self.max_connections = 100
        self._session: Optional[aiohttp.ClientSession] = None

    async def _get_session(self) -> aiohttp.ClientSession:
        """获取或创建HTTP会话"""
        if self._session is None or self._session.closed:
            timeout = aiohttp.ClientTimeout(total=self.timeout)
            connector = aiohttp.TCPConnector(limit=self.max_connections)
            self._session = aiohttp.ClientSession(timeout=timeout, connector=connector)
        return self._session

    async def post(self, url: str, data: dict, timeout: int = 30) -> dict:
        """发送POST请求"""
        try:
            session = await self._get_session()
            request_timeout = aiohttp.ClientTimeout(total=timeout)

            logger.info(f"发送POST请求 | URL: {url} | Data: {data}")
            async with session.post(url, json=data, timeout=request_timeout) as response:
                response.raise_for_status()
                response_data = await response.json()
                logger.info(f"POST响应 | Status: {response.status} | Data: {response_data}")
                return response_data

        except aiohttp.ClientConnectorError as e:
            logger.error(f"HTTP连接失败 | URL: {url} | Error: {type(e).__name__}: {e}", exc_info=True)
            raise AppException(
                message="调用外部HTTP服务失败，网络不可达",
                code=VoiceErrors.NETWORK_UNREACHABLE,
                data={"error_type": type(e).__name__, "error_msg": str(e), "url": url},
            ) from e
        except asyncio.TimeoutError as e:
            logger.error(f"HTTP请求超时 | URL: {url} | Error: {type(e).__name__}: {e}", exc_info=True)
            raise AppException(
                message="调用外部HTTP服务失败，请求超时",
                code=VoiceErrors.REQUEST_TIMEOUT,
                data={"error_type": type(e).__name__, "error_msg": str(e), "url": url},
            ) from e
        except aiohttp.ClientResponseError as e:
            logger.error(
                f"HTTP状态码错误 | URL: {url} | Status: {getattr(e, 'status', None)} | Error: {e}",
                exc_info=True,
            )
            raise AppException(
                message=f"调用外部HTTP服务失败，HTTP错误: {getattr(e, 'status', None)}",
                code=VoiceErrors.HTTP_ERROR,
                data={"status_code": getattr(e, "status", None), "error_msg": str(e), "url": url},
            ) from e
        except (aiohttp.ContentTypeError, json.JSONDecodeError) as e:
            logger.error(f"HTTP响应解析失败 | URL: {url} | Error: {type(e).__name__}: {e}", exc_info=True)
            raise AppException(
                message="调用外部HTTP服务失败，返回数据格式错误",
                code=VoiceErrors.JSON_PARSE_ERROR,
                data={"error_type": type(e).__name__, "error_msg": str(e), "url": url},
            ) from e
        except aiohttp.ClientError as e:
            logger.error(f"HTTP请求失败 | URL: {url} | Error: {type(e).__name__}: {e}", exc_info=True)
            raise AppException(
                message="调用外部HTTP服务失败",
                code=VoiceErrors.SYSTEM_ERROR,
                data={"error_type": type(e).__name__, "error_msg": str(e), "url": url},
            ) from e
        except Exception as e:
            logger.error(f"POST请求未知异常 | URL: {url} | Error: {type(e).__name__}: {e}", exc_info=True)
            raise AppException(
                message=f"调用外部HTTP服务失败，未知错误: {str(e)}",
                code=VoiceErrors.SYSTEM_ERROR,
                data={"error_type": type(e).__name__, "error_msg": str(e), "url": url},
            ) from e

    async def get(self, url: str, timeout: int = 30) -> dict:
        """发送GET请求"""
        try:
            session = await self._get_session()
            request_timeout = aiohttp.ClientTimeout(total=timeout)

            logger.info(f"发送GET请求 | URL: {url}")
            async with session.get(url, timeout=request_timeout) as response:
                response.raise_for_status()
                response_data = await response.json()
                logger.info(f"GET响应 | Status: {response.status} | Data: {response_data}")
                return response_data

        except aiohttp.ClientConnectorError as e:
            logger.error(f"HTTP连接失败 | URL: {url} | Error: {type(e).__name__}: {e}", exc_info=True)
            raise AppException(
                message="调用外部HTTP服务失败，网络不可达",
                code=VoiceErrors.NETWORK_UNREACHABLE,
                data={"error_type": type(e).__name__, "error_msg": str(e), "url": url},
            ) from e
        except asyncio.TimeoutError as e:
            logger.error(f"HTTP请求超时 | URL: {url} | Error: {type(e).__name__}: {e}", exc_info=True)
            raise AppException(
                message="调用外部HTTP服务失败，请求超时",
                code=VoiceErrors.REQUEST_TIMEOUT,
                data={"error_type": type(e).__name__, "error_msg": str(e), "url": url},
            ) from e
        except aiohttp.ClientResponseError as e:
            logger.error(
                f"HTTP状态码错误 | URL: {url} | Status: {getattr(e, 'status', None)} | Error: {e}",
                exc_info=True,
            )
            raise AppException(
                message=f"调用外部HTTP服务失败，HTTP错误: {getattr(e, 'status', None)}",
                code=VoiceErrors.HTTP_ERROR,
                data={"status_code": getattr(e, "status", None), "error_msg": str(e), "url": url},
            ) from e
        except (aiohttp.ContentTypeError, json.JSONDecodeError) as e:
            logger.error(f"HTTP响应解析失败 | URL: {url} | Error: {type(e).__name__}: {e}", exc_info=True)
            raise AppException(
                message="调用外部HTTP服务失败，返回数据格式错误",
                code=VoiceErrors.JSON_PARSE_ERROR,
                data={"error_type": type(e).__name__, "error_msg": str(e), "url": url},
            ) from e
        except aiohttp.ClientError as e:
            logger.error(f"HTTP请求失败 | URL: {url} | Error: {type(e).__name__}: {e}", exc_info=True)
            raise AppException(
                message="调用外部HTTP服务失败",
                code=VoiceErrors.SYSTEM_ERROR,
                data={"error_type": type(e).__name__, "error_msg": str(e), "url": url},
            ) from e
        except Exception as e:
            logger.error(f"GET请求未知异常 | URL: {url} | Error: {type(e).__name__}: {e}", exc_info=True)
            raise AppException(
                message=f"调用外部HTTP服务失败，未知错误: {str(e)}",
                code=VoiceErrors.SYSTEM_ERROR,
                data={"error_type": type(e).__name__, "error_msg": str(e), "url": url},
            ) from e

    async def close(self):
        """关闭HTTP会话"""
        if self._session and not self._session.closed:
            await self._session.close()
            logger.info("HTTP客户端已关闭")
