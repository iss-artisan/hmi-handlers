"""应用生命周期事件模块。"""

from loguru import logger
from contextlib import asynccontextmanager
from fastapi import FastAPI

from src.api.deps import get_ros2_client, get_heartbeat_scheduler
from src.core.config import settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理器。

    Args:
        app: FastAPI 应用实例

    Yields:
        None
    """
    # 启动
    logger.info("=" * 50)
    logger.info(f"正在启动 {settings.APP_NAME} v{settings.APP_VERSION}")
    logger.info("=" * 50)

    try:
        # 初始化 ROS 2 客户端
        ros2_client = get_ros2_client()
        await ros2_client.initialize()
        logger.info("ROS 2 客户端已初始化")

        # 启动心跳调度器
        heartbeat_scheduler = get_heartbeat_scheduler()
        await heartbeat_scheduler.start()
        logger.info("心跳调度器已启动")

        logger.info(f"{settings.APP_NAME} 启动成功")
        logger.info(f"监听地址: http://{settings.HOST}:{settings.PORT}")

    except Exception as e:
        logger.error(f"应用启动失败: {e}")
        raise

    yield

    # 关闭
    logger.info("正在关闭应用...")

    try:
        # 停止心跳调度器
        heartbeat_scheduler = get_heartbeat_scheduler()
        await heartbeat_scheduler.stop()
        logger.info("心跳调度器已停止")

        # 关闭 ROS 2 客户端
        ros2_client = get_ros2_client()
        await ros2_client.shutdown()
        logger.info("ROS 2 客户端已关闭")

        logger.info(f"{settings.APP_NAME} 已关闭")

    except Exception as e:
        logger.error(f"关闭过程中出错: {e}")
