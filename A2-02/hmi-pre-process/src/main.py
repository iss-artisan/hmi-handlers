from __future__ import annotations

import asyncio
import os
import sys
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from loguru import logger

from api.v2.router import router as v2_router
from core.api_models import ErrorResponse
from core.config import settings
from core.error_codes import Errors
from core.exceptions import AppError
from application import agent_client


def _setup_logging() -> None:
    # 优先写入配置中的日志目录；不可写时回退到项目内 logs/
    preferred = settings.LOG_DIR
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

    log_file_path = os.path.join(log_dir, "pre-process-handler.log")
    logger.add(
        log_file_path,
        format="{time} - {level} - {file}:{line} - {message}",
        level=settings.LOG_FILE_LEVEL,
        rotation=settings.LOG_FILE_MAX_SIZE,
        compression="zip",
        retention=settings.LOG_FILE_BACKUP_COUNT,
    )


async def _capabilities_report_loop() -> None:
    """
    能力上报循环逻辑：
    1. 上报次数为 N>0 时：
       - 共上报 N 次，每次之间间隔配置的秒数；
       - 某一次成功后也继续上报，直到累计 N 次；
       - 若 N 次全部失败，则退出当前进程。
    2. 上报次数为 -1 时：
       - 无限次上报，不因失败退出进程。
    """
    report_times = int(settings.AGENT_REPORT_TIMES)
    interval = settings.AGENT_REPORT_INTERVAL_SECONDS

    # 无限次上报模式
    if report_times == -1:
        logger.info(
            "能力上报配置为无限次重试模式（reportTimes = -1），将持续按间隔进行上报。"
        )
        while True:
            try:
                await agent_client.report_capabilities()
                # logger.info("能力上报成功（无限次模式），继续等待下次上报。")
            except Exception as e:
                logger.warning(f"能力上报失败（无限次模式）：{e}")
            await asyncio.sleep(interval)

    # 固定次数上报模式（N > 0）
    if report_times <= 0:
        logger.warning(
            f"能力上报次数配置为非正值（{report_times}），将不进行主动上报也不会退出进程。"
        )
        return

    success_any = False
    for attempt in range(1, report_times + 1):
        try:
            await agent_client.report_capabilities()
            success_any = True
            logger.info(
                f"能力上报成功（第 {attempt}/{report_times} 次），"
                "根据配置仍将继续上报直到达到总次数。"
            )
        except Exception as e:
            logger.warning(
                f"能力上报失败（第 {attempt}/{report_times} 次）：{e}"
            )

        if attempt < report_times:
            await asyncio.sleep(interval)

    if not success_any:
        logger.error(
            f"能力上报连续 {report_times} 次全部失败，进程即将退出。"
        )
        await agent_client.aclose()
        sys.exit(1)


@asynccontextmanager
async def lifespan(app: FastAPI):
    _setup_logging()
    disable_agent = not settings.AGENT_ENABLED
    report_task: asyncio.Task | None = None
    try:
        if not disable_agent:
            # 启动阶段：通过后台任务执行能力上报逻辑，不阻塞服务启动。
            report_task = asyncio.create_task(_capabilities_report_loop())
        yield
    finally:
        if report_task is not None:
            report_task.cancel()
            try:
                await report_task
            except asyncio.CancelledError:
                pass
        await agent_client.aclose()


app = FastAPI(title="pre-process-handler", version="2.0.0", lifespan=lifespan)


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError):
    return JSONResponse(
        status_code=200,
        content=ErrorResponse(
            code=exc.error.code, message=str(exc), data={}
        ).model_dump(),
    )


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception):
    logger.exception(f"未捕获异常: {exc}")
    return JSONResponse(
        status_code=200,
        content=ErrorResponse(
            code=Errors.INTERNAL.code, message="内部错误", data={}
        ).model_dump(),
    )


# v2 路由挂载（前缀从配置读取）
app.include_router(v2_router, prefix=settings.API_PREFIX)


if __name__ == "__main__":
    """
    允许直接通过：

        poetry run python src/main.py

    启动服务（内部使用 uvicorn.run）。
    """
    # 终端日志输出
    logger.remove()
    logger.add(
        sys.stdout,
        format="{time} - {level} - {file}:{line} - {message}",
        level="INFO",
    )

    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.RELOAD,
        log_level="debug",
    )
