"""FastAPI 应用入口点。

应用启动配置、中间件注册、异常处理器注册等。
"""
import sys
import uvicorn
from pathlib import Path
from loguru import logger
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import ValidationError
from fastapi.exceptions import RequestValidationError, ResponseValidationError

from src.core.config import settings
from src.core.events import lifespan
from src.api.v2.router import router as api_v2_router
from src.core.exceptions import (
    AppException,
    TimeoutException,
    app_exception_handler,
    validation_exception_handler,
    response_validation_handler,
    catch_all_exception_handler,
    timeout_exception_handler,
)


def init_logger():
    """初始化日志配置。

    配置终端和文件日志输出。
    """
    # 配置 Loguru
    logger.remove()  # 移除默认的日志处理器

    # 添加终端日志输出
    logger.add(
        sys.stdout,  # 输出到终端
        format="{time:YYYY-MM-DD HH:mm:ss} - {level} - {file}:{line} - {message}",
        level="INFO",
    )

    # 确保日志目录存在
    log_dir = Path(settings.LOG_DIR)
    log_dir.mkdir(parents=True, exist_ok=True)

    # 添加文件日志输出
    log_file = log_dir / "hmi-status.log"
    logger.add(
        log_file,
        format="{time:YYYY-MM-DD HH:mm:ss} - {level} - {file}:{line} - {message}",
        level=settings.LOG_FILE_LEVEL,
        rotation=settings.LOG_FILE_MAX_SIZE,  # 文件大小轮转
        retention=settings.LOG_FILE_BACKUP_COUNT,  # 保留文件数量
        encoding="utf-8",
        enqueue=True,  # 异步写入
    )

    logger.info("日志初始化完成")


# 初始化日志（必须在应用创建之前）
init_logger()


def create_app() -> FastAPI:
    """创建并配置 FastAPI 应用。

    Returns:
        配置好的 FastAPI 应用
    """
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="HMI Status Handler - 机器人状态监控和控制 API",
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    # CORS 中间件
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 包含路由
    app.include_router(api_v2_router)

    # ========== 注册异常处理器 ==========
    # 应用自定义异常（业务异常）
    app.add_exception_handler(AppException, app_exception_handler)
    app.add_exception_handler(TimeoutException, timeout_exception_handler)

    # 请求验证异常（参数错误）
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(ValidationError, validation_exception_handler)

    # 响应验证异常（服务器问题）
    app.add_exception_handler(ResponseValidationError, response_validation_handler)

    # 全局异常捕获（兜底处理）
    app.add_exception_handler(Exception, catch_all_exception_handler)

    # ========== 健康检查端点 ==========
    @app.get("/")
    async def root():
        """根端点 - 应用状态检查。"""
        return {
            "name": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "status": "running",
        }

    return app


# 创建应用实例
app = create_app()


if __name__ == "__main__":
    logger.info(f"启动服务器：http://{settings.HOST}:{settings.PORT}")

    uvicorn.run(
        "src.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_level=settings.LOG_LEVEL.lower(),
    )
