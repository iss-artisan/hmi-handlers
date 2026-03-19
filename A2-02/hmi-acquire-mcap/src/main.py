import sys
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from loguru import logger

from src.api.v2.router import api_router
from src.application.services import RecordingService, RobotInfoProvider, TopicResolver
from src.application.use_cases import CollectorUseCases
from src.core.config import settings
from src.core.exceptions import AppException, app_exception_handler, validation_exception_handler
from src.infrastructure.external.agent_client import AgentCapabilityReporter
from src.infrastructure.external.http_client import HttpClient
from src.infrastructure.external.process_manager import RosbagProcessManager


def init_logger() -> None:
    # 控制台和文件双通道日志，便于临时部署时快速排查问题。
    logger.remove()
    logger.add(
        sys.stdout,
        format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {file}:{line} | {message}",
        level=settings.logging.level,
    )

    log_dir = Path(settings.logging.file_path)
    log_dir.mkdir(parents=True, exist_ok=True)
    logger.add(
        log_dir / "hmi-acquire-mcap.log",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {file}:{line} | {message}",
        level=settings.logging.level,
        rotation=settings.logging.rotation,
        retention=settings.logging.retention,
        encoding="utf-8",
        enqueue=True,
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 统一在生命周期里初始化和释放外部资源，避免全局副作用。
    init_logger()
    logger.info("启动 {} v{}", settings.app.name, settings.app.version)

    http_client = HttpClient()
    topic_resolver = TopicResolver()
    robot_info_provider = RobotInfoProvider(http_client)
    process_manager = RosbagProcessManager(
        storage=settings.record.storage,
        env_setup_script=settings.record.env_setup_script,
    )
    recording_service = RecordingService(robot_info_provider, topic_resolver, process_manager)
    use_cases = CollectorUseCases(recording_service)
    reporter = AgentCapabilityReporter(http_client, use_cases.capability_payload)

    app.state.http_client = http_client
    app.state.use_cases = use_cases
    app.state.reporter = reporter

    await reporter.start()
    try:
        yield
    finally:
        await reporter.stop()
        await use_cases.shutdown()
        await http_client.close()
        logger.info("应用已关闭")


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app.name,
        description=settings.app.description,
        version=settings.app.version,
        debug=settings.app.debug,
        docs_url="/docs" if settings.app.enable_docs else None,
        redoc_url="/redoc" if settings.app.enable_docs else None,
        openapi_url="/openapi.json" if settings.app.enable_docs else None,
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors.origins,
        allow_credentials=settings.cors.allow_credentials,
        allow_methods=settings.cors.allow_methods,
        allow_headers=settings.cors.allow_headers,
    )
    app.add_exception_handler(AppException, app_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, global_exception_handler)
    app.include_router(api_router, prefix=settings.server.route_prefix)

    @app.get("/")
    async def root() -> dict:
        return {
            "message": f"{settings.app.name} is running",
            "version": settings.app.version,
        }

    return app


async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("未捕获异常，url={}", request.url)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"code": -1, "message": str(exc), "data": {}},
    )


app = create_app()


def main() -> None:
    uvicorn.run(
        "src.main:app",
        host=settings.server.host,
        port=settings.server.port,
        reload=settings.server.reload,
        log_level=settings.logging.level.lower(),
        access_log=False,
    )


if __name__ == "__main__":
    main()