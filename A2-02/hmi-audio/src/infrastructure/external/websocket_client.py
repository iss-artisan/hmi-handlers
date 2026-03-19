"""WebSocket client - WebSocket客户端"""

import asyncio
import json
import websockets
from typing import Optional
from loguru import logger

from src.application.interfaces.external_services import IWebSocketClient
from src.core.config import settings
from src.core.error_codes import VoiceErrors
from src.core.exceptions import AppException, VoiceException


class WebSocketClient(IWebSocketClient):
    """WebSocket客户端实现"""

    def __init__(self):
        self.uri = settings.WS_URI
        self.headers = {
            "x-topics": settings.WS_TOPICS,
            "x-api-key": settings.WS_API_KEY,
        }
        self.reconnect_interval = settings.WS_RECONNECT_INTERVAL
        self.max_retries = settings.WS_MAX_RETRIES

        self.websocket: Optional[websockets.WebSocketClientProtocol] = None
        self._connected = False
        self._stop_event = asyncio.Event()
        self._response_task: Optional[asyncio.Task] = None

        # 等待响应的 Future 字典: {request_id: asyncio.Future}
        self._pending_requests: dict[int, asyncio.Future] = {}

    async def connect(self, max_attempts: int = 1) -> bool:
        """建立WebSocket连接

        Args:
            max_attempts: 最大尝试次数，默认为 1（不重试），-1 表示无限重试

        Returns:
            连接是否成功
        """
        retry_count = 0

        while not self._stop_event.is_set():
            try:
                logger.info(f"正在连接WebSocket服务器: {self.uri}")
                self.websocket = await websockets.connect(
                    self.uri,
                    extra_headers=self.headers,
                    ping_interval=30,
                    ping_timeout=10,
                )
                self._connected = True
                logger.info(f"WebSocket连接成功: {self.uri}")

                # 启动响应处理任务
                self._response_task = asyncio.create_task(self._handle_responses())

                return True

            except Exception as e:
                logger.error(f"WebSocket连接失败: {e}")
                retry_count += 1

                # 重试逻辑: -1=无限重试, 0=不重试, >0=最多重试N次
                if max_attempts == -1:
                    pass  # 无限重试
                elif max_attempts == 0:
                    logger.error("配置为不重试，连接失败后停止")
                    return False
                elif retry_count >= max_attempts:
                    logger.error(f"达到最大尝试次数: {max_attempts}")
                    return False

                # 检查是否应该停止
                if self._stop_event.is_set():
                    logger.info("收到停止信号，停止重连")
                    return False

                await asyncio.sleep(self.reconnect_interval)

        return False

    async def disconnect(self):
        """断开WebSocket连接"""
        logger.info("正在断开WebSocket连接...")
        self._stop_event.set()
        self._connected = False

        if self.websocket:
            try:
                await self.websocket.close()
            except Exception as e:
                logger.debug(f"关闭WebSocket连接时出现异常: {e}")

        if self._response_task and not self._response_task.done():
            self._response_task.cancel()
            try:
                await self._response_task
            except asyncio.CancelledError:
                pass

        self.websocket = None
        logger.info("WebSocket连接已断开")

    async def send_broadcast(self, broadcast: dict) -> dict:
        """发送播报消息（不等待响应）"""
        # 检查连接状态，不主动重连
        if not await self.is_connected():
            logger.error("WebSocket未连接，无法发送消息")
            raise AppException(
                message="WebSocket未连接",
                code=VoiceErrors.WEBSOCKET_NOT_CONNECTED,
                data={"broadcast": broadcast},
            )

        try:
            message = json.dumps(broadcast, ensure_ascii=False)
            await self.websocket.send(message)
            logger.info(f"发送播报消息: {message}")
            return {}

        except websockets.exceptions.ConnectionClosed:
            logger.warning("WebSocket连接已关闭")
            self._connected = False
            raise AppException(
                message="WebSocket连接已关闭",
                code=VoiceErrors.WEBSOCKET_UNAVAILABLE,
                data={"broadcast": broadcast},
            )
        except Exception as e:
            logger.error(f"发送消息失败: {e}", exc_info=True)
            raise AppException(
                message=f"发送消息失败: {str(e)}",
                code=VoiceErrors.SYSTEM_ERROR,
                data={"error_type": type(e).__name__, "error_msg": str(e), "broadcast": broadcast},
            ) from e

    async def send_and_wait(self, broadcast: dict, timeout: float = 5.0) -> dict:
        """发送消息并等待响应

        Args:
            broadcast: 发送的消息字典，必须包含 request_id
            timeout: 等待响应的超时时间（秒）

        Returns:
            服务器响应字典
        """
        request_id = broadcast.get("request_id")
        if not request_id:
            raise ValueError("broadcast must contain request_id")

        # 检查连接状态，不主动重连
        if not await self.is_connected():
            logger.error("WebSocket未连接，无法发送消息")
            raise AppException(
                message="WebSocket未连接",
                code=VoiceErrors.WEBSOCKET_NOT_CONNECTED,
                data={"broadcast": broadcast},
            )

        # 检查是否已存在相同的 request_id（避免重复 ID 导致 Future 被覆盖）
        if request_id in self._pending_requests:
            logger.warning(f"request_id {request_id} 已存在，可能存在重复请求。将取消旧请求。")
            old_future = self._pending_requests[request_id]
            if not old_future.done():
                old_future.cancel()

        # 创建 Future 用于等待响应
        future = asyncio.Future()
        self._pending_requests[request_id] = future
        logger.debug(
            f"创建 Future | request_id: {request_id} | 当前待处理请求数: {len(self._pending_requests)}"
        )

        try:
            # 发送消息
            message = json.dumps(broadcast, ensure_ascii=False)
            await self.websocket.send(message)
            logger.info(f"发送消息并等待响应: {message}")

            # 等待响应
            response = await asyncio.wait_for(future, timeout=timeout)
            logger.info(f"响应已返回 | request_id: {request_id}")
            # 对端业务失败：统一抛出 VoiceException（保留对端 code/message/data）
            if isinstance(response, dict) and response.get("code") not in (None, 0):
                raise VoiceException(
                    message=response.get("message", "WebSocket请求失败"),
                    code=int(response.get("code")),
                    data=response,
                )
            return response

        except asyncio.TimeoutError:
            logger.warning(f"等待响应超时 | request_id: {request_id} | timeout: {timeout}s")
            raise AppException(
                message="等待响应超时",
                code=VoiceErrors.WEBSOCKET_TIMEOUT,
                data={"broadcast": broadcast, "timeout": timeout},
            )
        except websockets.exceptions.ConnectionClosed:
            logger.warning("WebSocket连接已关闭")
            self._connected = False
            raise AppException(
                message="WebSocket连接已关闭",
                code=VoiceErrors.WEBSOCKET_UNAVAILABLE,
                data={"broadcast": broadcast},
            )
        except VoiceException:
            raise
        except Exception as e:
            logger.error(f"发送消息并等待响应失败: {e}", exc_info=True)
            raise AppException(
                message=f"发送消息并等待响应失败: {str(e)}",
                code=VoiceErrors.SYSTEM_ERROR,
                data={"error_type": type(e).__name__, "error_msg": str(e), "broadcast": broadcast},
            ) from e
        finally:
            # 清理 Future
            self._pending_requests.pop(request_id, None)

    async def is_connected(self) -> bool:
        """检查连接状态"""
        return self._connected and self.websocket and not self.websocket.closed

    async def _handle_responses(self):
        """处理WebSocket响应"""
        try:
            logger.info("响应处理任务已启动")
            while not self._stop_event.is_set() and self.websocket:
                try:
                    response = await asyncio.wait_for(self.websocket.recv(), timeout=1.0)
                    asyncio.create_task(self._process_response(response))

                except asyncio.TimeoutError:
                    continue
                except websockets.exceptions.ConnectionClosed:
                    logger.info("WebSocket连接已关闭")
                    self._connected = False
                    break

        except asyncio.CancelledError:
            logger.info("响应处理任务已取消")
        except Exception as e:
            logger.error(f"响应处理任务异常: {e}", exc_info=True)

    async def _process_response(self, response_text: str):
        """处理响应消息"""
        try:
            if not response_text or not response_text.strip():
                return

            response_data = json.loads(response_text)

            # 验证必填字段
            required_fields = ["code", "request_id", "event_type"]
            for field in required_fields:
                if field not in response_data:
                    logger.error(f"响应消息缺少必填字段: {field} | 原始响应: {response_text[:300]}")
                    # 尽力把错误回传给等待方（如果能拿到 request_id）
                    req_id = response_data.get("request_id")
                    try:
                        if isinstance(req_id, str):
                            req_id = int(req_id)
                    except Exception:
                        req_id = None
                    if req_id in self._pending_requests:
                        future = self._pending_requests[req_id]
                        if not future.done():
                            future.set_result(
                                {
                                    "code": VoiceErrors.SYSTEM_ERROR,
                                    "message": "响应消息缺少必填字段",
                                    "data": {"missing_field": field, "raw": response_text[:300]},
                                }
                            )
                    return

            code = response_data.get("code")
            message = response_data.get("message", "")
            request_id = response_data.get("request_id")
            event_type = response_data.get("event_type")

            # 将 request_id 转换为 int（JSON 解析出来的是字符串）
            if isinstance(request_id, str):
                request_id = int(request_id)

            # 处理响应
            if code == 0:
                logger.info(
                    f"消息接收成功 | code: {code}, message: {message}, request_id: {request_id}, event_type: {event_type}"
                )
            else:
                logger.error(
                    f"消息处理失败 | code: {code}, message: {message}, request_id: {request_id}, event_type: {event_type}"
                )

            # 检查是否有等待该响应的 Future
            if request_id in self._pending_requests:
                future = self._pending_requests[request_id]
                if not future.done():
                    future.set_result(response_data)

        except json.JSONDecodeError as e:
            logger.error(f"响应JSON解析失败: {e}, 原始消息: {response_text}", exc_info=True)
        except Exception as e:
            logger.error(f"处理响应异常: {e}", exc_info=True)
