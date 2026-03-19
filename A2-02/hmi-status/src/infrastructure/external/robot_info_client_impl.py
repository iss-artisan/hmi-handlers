"""机器人信息 HTTP 客户端实现。"""
import httpx
from loguru import logger
from typing import Optional
from src.core.config import settings
from src.core.exceptions import ExternalServiceException
from src.domain.schemas.robot import RobotInfo, CameraInfo


class RobotInfoClient:
    """机器人信息 HTTP 客户端。"""

    def __init__(self):
        """初始化机器人信息客户端。"""
        self.base_url = settings.ROBOT_INFO_URL
        self.endpoint = settings.ROBOT_INFO_ENDPOINT
        self._timeout: Optional[httpx.Timeout] = httpx.Timeout(10.0)

    async def get_robot_info(self) -> RobotInfo:
        """从 HTTP 接口获取机器人基本信息。

        Returns:
            机器人基本信息

        Raises:
            ExternalServiceException: 如果请求失败
        """
        url = f"{self.base_url}{self.endpoint}"
        logger.info(f"请求机器人信息：{url}")

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                response = await client.get(url)

                if response.status_code == 200:
                    data = response.json()
                    if data.get("code") == 200:
                        robot_data = data.get("data", {})

                        # 映射字段：model -> machine_type, eeType -> end_effector_type, dn -> aid
                        machine_type = (
                            f"{robot_data.get('categoryKey')}-{robot_data.get('productKey')}"
                        )
                        end_effector_type = robot_data.get("eeType")
                        aid = robot_data.get("dn")
                        return RobotInfo(
                            version_list=[],  # 从 ROS2 topic 获取
                            camera_info=CameraInfo(config="", camera_names=[]),  # 从 ROS2 topic 获取
                            machine_type=machine_type,
                            end_effector_type=end_effector_type,
                            aid=aid,
                        )
                    else:
                        error_msg = data.get("errorMsg") or data.get("msg", "未知错误")
                        logger.warning(f"机器人信息接口返回错误：{error_msg}")
                        raise ExternalServiceException(detail=f"获取机器人信息失败：{error_msg}")
                else:
                    logger.error(f"机器人信息接口返回状态 {response.status_code}: {response.text}")
                    raise ExternalServiceException(detail=f"机器人信息接口返回状态 {response.status_code}")

        except httpx.TimeoutException as e:
            logger.error(f"机器人信息请求超时：{e}")
            raise ExternalServiceException(detail="机器人信息请求超时")

        except httpx.HTTPError as e:
            logger.error(f"机器人信息 HTTP 错误：{e}")
            raise ExternalServiceException(detail=f"机器人信息 HTTP 错误：{str(e)}")

        except Exception as e:
            logger.error(f"获取机器人信息失败：{e}")
            raise ExternalServiceException(detail=f"获取机器人信息失败：{str(e)}")
