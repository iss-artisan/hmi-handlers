import asyncio
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from loguru import logger
import uvicorn

from postprocess.core.config import settings
from postprocess.api import api_router
from postprocess.core.exceptions import PostProcessException
from postprocess.utils.http_util import report_capabilities


async def schedule_capabilities_report():
    """定时上报能力的协程任务"""
    # 初始延迟
    await asyncio.sleep(1)

    logger.info(f"开始定时上报能力，间隔: 1 秒")

    # 上报成功直接结束，失败重试2次，间隔10秒，3次失败则把整个项目停止运行
    retry_count = 0
    max_retries = 3
    while retry_count < max_retries:
        try:
            logger.info("执行能力上报")
            success = await report_capabilities()
            if success:
                logger.info("能力上报成功")
                break
            else:
                retry_count += 1
        except Exception as e:
            logger.error(f"能力上报失败: {e}")
            retry_count += 1
        await asyncio.sleep(10)  # 等待10秒后重试

    if retry_count == max_retries:
        logger.error("能力上报失败，3次重试均失败，停止项目运行")

        # 检查是否是调试模式
        import sys
        is_debug = sys.gettrace() is not None

        if is_debug:
            # 在调试模式下，抛出异常让调试器捕获
            raise RuntimeError("能力上报失败，3次重试均失败")
        else:
            # 在生产模式下，强制退出
            os._exit(1)



@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    应用生命周期管理

    - 启动时: 初始化资源
    - 关闭时: 清理资源
    """
    # 启动时
    logger.info(f"Starting {settings.APP_NAME} v{settings.APP_VERSION}")
    logger.info(f"Debug mode: {settings.DEBUG}")
    logger.info(f"Listening on {settings.HOST}:{settings.PORT}")
    await schedule_capabilities_report()

    yield

    # 关闭时
    logger.info(f"Shutting down {settings.APP_NAME}")


# 创建FastAPI应用实例
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=settings.APP_DESCRIPTION,
    debug=settings.DEBUG,
    lifespan=lifespan,
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
    openapi_url="/openapi.json" if settings.DEBUG else None,
)

# 添加CORS中间件
# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=settings.CORS_ORIGINS,
#     allow_credentials=True,
#     allow_methods=["*"],
#     allow_headers=["*"],
# )

# 注册API路由
app.include_router(
    api_router,
    prefix=settings.API_V2_PREFIX
)


# 自定义异常处理器
@app.exception_handler(PostProcessException)
async def post_process_exception_handler(request, exc: PostProcessException):
    """后处理异常处理器"""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "code": exc.status_code,
            "message": str(exc.detail),
            "data": {}
        }
    )


@app.exception_handler(Exception)
async def generic_exception_handler(request, exc: Exception):
    """通用异常处理器"""
    logger.error(f"Unhandled exception: {str(exc)}")
    return JSONResponse(
        status_code=500,
        content={
            "code": 500,
            "message": f"内部服务器错误: {str(exc)}",
            "data": {}
        }
    )


# 健康检查接口
@app.get("/health", tags=["健康检查"])
async def health_check():
    """健康检查接口"""
    payload = {
        "handlerName": settings.APP_NAME,
        "host": settings.HOST,
        "port": settings.PORT,
        "baseUrl": settings.API_V2_PREFIX,
        "modules": {
            "postProcess": {
                "support": True,
                "config": [],
            }
        }
    }
    return {
        "code": 0,
        "message": "",
        "data": payload
    }
# 健康检查接口（带 API 前缀）
@app.get(f"{settings.API_V2_PREFIX}/health_check", tags=["健康检查"])
async def health_check_v2():
    """健康检查接口（带前缀版本）"""
    payload = {
        "handlerName": settings.APP_NAME,
        "host": settings.HOST,
        "port": settings.PORT,
        "baseUrl": settings.API_V2_PREFIX,
        "modules": {
            "postProcess": {
                "support": True,
                "config": [],
            }
        }
    }
    return {
        "code": 0,
        "message": "",
        "data": payload
    }


# # 健康检查接口（health_check 别名，兼容调用方）
# @app.get(f"{settings.API_V2_PREFIX}/health_check", tags=["健康检查"])
# async def health_check_alias():
#     """健康检查接口，与 /health 返回一致"""
#     return await health_check_v2()


# 根路径
@app.get("/", tags=["根路径"])
async def root():
    """根路径"""
    return {
        "message": f"Welcome to {settings.APP_NAME}",
        "version": settings.APP_VERSION,
        "docs": "/docs" if settings.DEBUG else None
    }


if __name__ == "__main__":
    # 启动服务器
    uvicorn.run(
        "postprocess.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.RELOAD,
        workers=settings.WORKERS if not settings.RELOAD else 1,
        log_level=settings.LOG_LEVEL.lower()
    )