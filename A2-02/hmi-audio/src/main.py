"""Main entry point - 主入口"""
import asyncio
import sys
import uvicorn
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError, ResponseValidationError
from loguru import logger

from src.core.config import settings
from src.api.v2.router import api_router
from src.application import websocket_client, http_client, agent_client
from src.core.error_codes import VoiceErrors
from src.core.exceptions import (
    AppException,
    app_exception_handler,
    request_validation_exception_handler,
    pydantic_validation_exception_handler,
    response_validation_handler,
)
from pydantic import ValidationError


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时执行
    init_logger()
    logger.info(f"启动 {settings.APP_NAME} v{settings.APP_VERSION}")
    # 启动后台任务（WebSocket 监控、Agent 能力上报）
    ws_monitor_task = None
    capability_task = None
    try:
        # 启动WebSocket监控任务（负责连接和自动重连）
        ws_monitor_task = asyncio.create_task(ws_monitor())
        logger.info("WebSocket监控任务已启动")
        # 启动 Agent 能力上报任务（后台执行，避免阻塞应用启动）
        capability_task = asyncio.create_task(agent_client.start_capability_report())
        logger.info("Agent 能力上报任务已启动")
        yield
    finally:
        # 关闭时执行
        logger.info("应用正在关闭...")
        # 停止 Agent 客户端任务
        await agent_client.stop()
        # 断开WebSocket连接
        await websocket_client.disconnect()
        if ws_monitor_task:
            ws_monitor_task.cancel()
            try:
                await ws_monitor_task
            except asyncio.CancelledError:
                pass
        if capability_task:
            capability_task.cancel()
            try:
                await capability_task
            except asyncio.CancelledError:
                pass
        # 关闭HTTP客户端
        await http_client.close()
        logger.info("应用已关闭")


async def ws_monitor():
    """WebSocket连接监控和自动重连"""
    max_attempts = settings.WS_MAX_RETRIES
    if max_attempts == -1:
        logger.info("WebSocket配置为无限重连模式")
    else:
        logger.info(f"WebSocket配置为最多重连 {max_attempts} 次")

    while not websocket_client._stop_event.is_set():
        # 检查连接状态
        if await websocket_client.is_connected():
            await asyncio.sleep(5)  # 每5秒检查一次
            continue

        # 尝试连接
        logger.info("WebSocket未连接，正在尝试连接...")
        success = await websocket_client.connect(max_attempts=1)
        if success:
            logger.info("WebSocket连接成功")
        else:
            if max_attempts == -1:
                logger.warning("WebSocket连接失败，将在5秒后重试...")
                await asyncio.sleep(5)
            else:
                logger.error("WebSocket连接失败，停止重试")
                break


def init_logger():
    """配置Loguru日志"""
    logger.remove()

    # 添加终端日志输出
    logger.add(
        sys.stdout,
        format="{time} - {level} - {file}:{line} - {message}",
        level=settings.LOG_LEVEL,
    )

    # 确保日志目录存在
    import pathlib

    log_dir = pathlib.Path(settings.LOG_FILE_PATH)
    log_dir.mkdir(parents=True, exist_ok=True)

    # 添加文件日志输出
    log_file = log_dir / "hmi-broadcast.log"
    logger.add(
        log_file,
        format="{time:YYYY-MM-DD HH:mm:ss} - {level} - {file}:{line} - {message}",
        level=settings.LOG_LEVEL,
        rotation=settings.LOG_ROTATION,
        retention=settings.LOG_RETENTION,
        encoding="utf-8",
        enqueue=True,
    )


def create_app() -> FastAPI:
    """创建FastAPI应用"""
    app = FastAPI(
        title=settings.APP_NAME,
        description=settings.APP_DESCRIPTION,
        version=settings.APP_VERSION,
        debug=settings.APP_DEBUG,
        docs_url="/docs" if settings.APP_ENABLE_DOCS else None,
        redoc_url="/redoc" if settings.APP_ENABLE_DOCS else None,
        openapi_url="/openapi.json" if settings.APP_ENABLE_DOCS else None,
        lifespan=lifespan,
    )

    # 配置 CORS 中间件
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=settings.CORS_ALLOW_CREDENTIALS,
        allow_methods=settings.CORS_ALLOW_METHODS,
        allow_headers=settings.CORS_ALLOW_HEADERS,
    )
    # 注册异常处理器
    app.add_exception_handler(AppException, app_exception_handler)
    app.add_exception_handler(RequestValidationError, request_validation_exception_handler)
    app.add_exception_handler(ValidationError, pydantic_validation_exception_handler)
    app.add_exception_handler(ResponseValidationError, response_validation_handler)
    app.add_exception_handler(Exception, global_exception_handler)

    # 根路由
    app.get("/")(root)

    # 健康检查路由
    app.get("/health")(health_check)

    # 设置路由
    app.include_router(api_router, prefix=settings.API_PREFIX)

    return app


async def global_exception_handler(request: Request, exc: Exception):
    """捕获所有未被处理的异常，防止程序崩溃"""
    logger.error(
        f"[GlobalExceptionHandler] 未捕获的异常 | URL: {request.url} | Error: {type(exc).__name__}: {exc}",
        exc_info=True,
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "code": VoiceErrors.SYSTEM_ERROR,
            "message": "服务器内部错误",
            "data": None,
        },
    )


async def root():
    """根路由"""
    return {
        "message": f"{settings.APP_NAME} is running",
        "version": settings.APP_VERSION,
        "docs": "/docs" if settings.APP_ENABLE_DOCS else "disabled",
    }


async def health_check():
    """健康检查"""
    return {"status": "healthy", "version": settings.APP_VERSION}


# 创建应用实例（供 uvicorn 使用）
app = create_app()


def main():
    """主函数"""

    uvicorn.run(
        "src.main:app",
        host="0.0.0.0",
        port=settings.PORT,
        reload=settings.RELOAD,
        log_level="info",
        access_log=True,
    )


if __name__ == "__main__":
    main()
