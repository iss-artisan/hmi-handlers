from __future__ import annotations

import os
import sys
from contextlib import asynccontextmanager
import asyncio
from typing import Any, Dict

import httpx
import uvicorn
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError, ResponseValidationError
from fastapi.responses import JSONResponse
from loguru import logger
from pydantic import ValidationError

from api.v2.router import router as v2_router
from application.capability_store import CapabilityStore
from application.collect_orchestrator import CollectOrchestrator
from core.config import settings
from core.error_codes import CommonErrors
from core.exceptions import (
    AppException,
    app_exception_handler,
    response_validation_handler,
    validation_exception_handler,
)
from infrastructure.http_clients import ExternalClients
from shared.schemas import ApiResponse, CapabilityPayload


def _setup_logging() -> None:
    """
    初始化 loguru 日志落盘。

    约定：
    - 优先写入配置里的 `logging.dir`
    - 若目录不可写，则回退到当前工作目录下的 `./logs`
    """
    # 优先写入配置中的日志目录；不可写时回退到项目内 logs/
    preferred = settings.logging.dir
    fallback = os.path.join(os.getcwd(), "logs")

    log_dir = str(preferred)
    try:
        os.makedirs(log_dir, exist_ok=True)
        test_path = os.path.join(log_dir, ".write_test")
        with open(test_path, "w", encoding="utf-8") as f:
            f.write("ok")
        os.remove(test_path)
    except Exception:
        log_dir = fallback
        os.makedirs(log_dir, exist_ok=True)

    log_file_path = os.path.join(log_dir, "collector-handler.log")
    logger.add(
        log_file_path,
        format="{time} - {level} - {file}:{line} - {message}",
        level=settings.logging.level,
        rotation=settings.logging.maxSize,
        compression="zip",
        retention=settings.logging.backupCount,
    )


async def _build_collector_capability_payload(app: FastAPI) -> Dict[str, Any]:
    """
    组装 collector 对外能力 payload（用于：
    - 定时向 Agent 上报 capabilities
    - 也可复用在健康检测中保持一致
    ）

    规则：
    - modules：合并 mcap + camera 两者上报的 modules
    - wsPort/wsBaseUrl：**以 camera 上报为准**
    """
    store: CapabilityStore = app.state.capability_store
    modules = await store.merged_modules()
    camera = await store.get_source_payload("hmi-acquire-camera")
    payload = CapabilityPayload(
        handlerName=settings.handler_name,
        host="127.0.0.1" if settings.server.host == "0.0.0.0" else settings.server.host,
        port=settings.server.port,
        baseUrl=settings.api_prefix,
        wsPort=camera.wsPort if camera else None,
        wsBaseUrl=camera.wsBaseUrl if camera else "",
        modules=modules,
    )
    return payload.model_dump(exclude_none=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    FastAPI 生命周期：
    - 初始化日志
    - 初始化 httpx client
    - 初始化能力缓存/采集编排器
    - 若启用 agent 上报：启动定时任务，并在启动时立即上报一次（失败不阻塞启动）
    """
    _setup_logging()

    disable_agent = not settings.agent.enabled

    timeout = httpx.Timeout(settings.agent.timeoutSeconds)
    client = httpx.AsyncClient(timeout=timeout)
    clients = ExternalClients(
        client,
        agent_base=settings.agent_base_url(),
    )

    app.state.http_client = client
    app.state.clients = clients
    app.state.capability_store = CapabilityStore()
    app.state.orchestrator = CollectOrchestrator(clients, app.state.capability_store)

    scheduler = AsyncIOScheduler()
    app.state.scheduler = scheduler

    async def _report_once() -> bool:
        """
        单次向 Agent 上报能力。

        返回：
        - True：Agent 正常返回（不区分业务状态码，只要 HTTP 请求未抛异常即认为成功）
        - False：请求过程中出现异常（网络错误/超时等）
        """
        try:
            payload = await _build_collector_capability_payload(app)
            await clients.post_agent_capabilities(payload)
            return True
        except Exception as e:
            logger.error("上报给agent失败: {}", e)
            return False

    try:
        if not disable_agent:
            interval = settings.agent.reportIntervalSeconds
            report_count = settings.agent.reportCount  # -1 表示无限次

            if report_count == -1:
                # 无限次：按间隔重试直到成功一次，然后启动定时任务持续上报
                while True:
                    if await _report_once():
                        logger.info("向 Agent 上报成功，将按间隔 {} 秒持续上报。", interval)
                        scheduler.add_job(_report_once, "interval", seconds=interval)
                        scheduler.start()
                        break
                    logger.warning("上报失败，{} 秒后重试。", interval)
                    await asyncio.sleep(interval)
            else:
                # 有限次：必须成功上报满 report_count 次才停止；某次成功也继续上报直到满 N 次；连续 report_count 次失败则退出进程
                success_count = 0
                consecutive_failures = 0
                while success_count < report_count:
                    if await _report_once():
                        success_count += 1
                        consecutive_failures = 0
                        logger.info("向 Agent 上报成功 {}/{} 次。", success_count, report_count)
                        if success_count >= report_count:
                            break
                    else:
                        consecutive_failures += 1
                        logger.warning("上报失败（连续 {} 次），{} 秒后重试。", consecutive_failures, interval)
                        if consecutive_failures >= report_count:
                            logger.error("连续 {} 次上报均失败，进程退出。", report_count)
                            await client.aclose()
                            raise RuntimeError("failed to report capabilities to agent")
                    await asyncio.sleep(interval)
        yield
    finally:
        # 应用关闭时，尽量优雅地停止所有仍在运行的采集任务
        try:
            orchestrator: CollectOrchestrator = app.state.orchestrator  # type: ignore[attr-defined]
            await orchestrator.shutdown()
        except Exception as e:
            logger.warning("shutdown orchestrator failed: {}", e)

        try:
            scheduler.shutdown(wait=False)
        except Exception:
            pass
        await client.aclose()


app = FastAPI(title="collector-handler", version="v2", lifespan=lifespan)
app.include_router(v2_router, prefix=settings.api_prefix)

# 注册异常处理器（更清晰的分层异常机制）
app.add_exception_handler(AppException, app_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(ValidationError, validation_exception_handler)
app.add_exception_handler(ResponseValidationError, response_validation_handler)


@app.exception_handler(Exception)
async def catch_all_exception_handler(_request: Request, exc: Exception):
    """捕获所有未被处理的异常，防止程序崩溃"""
    logger.exception("未捕获异常: {}", exc)
    return JSONResponse(
        status_code=200,
        content={"code": CommonErrors.SYSTEM_ERROR, "message": "服务器内部错误", "data": {}},
    )


if __name__ == "__main__":
    """
    允许直接通过：

        poetry run python src/main.py

    启动服务（内部使用 uvicorn.run）。
    """
    # # 终端日志输出
    # logger.remove()
    logger.add(
        sys.stdout,
        format="{time} - {level} - {file}:{line} - {message}",
        level="INFO",
    )

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=settings.server.port,
        reload=settings.server.reload,
        log_level="info",
        access_log=True
    )
