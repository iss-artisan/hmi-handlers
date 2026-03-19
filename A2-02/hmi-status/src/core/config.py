"""Application configuration module."""
from typing import List, Dict, Any
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field
import yaml
import os


class Settings(BaseSettings):
    """应用配置类（使用 Pydantic）。"""

    # 应用配置
    APP_NAME: str = Field(default="hmi-status-handler", description="应用名称")
    APP_VERSION: str = Field(default="1.0.0", description="应用版本")
    DEBUG: bool = Field(default=False, description="调试模式")

    # 日志配置
    LOG_LEVEL: str = Field(default="INFO", description="日志级别")
    LOG_DIR: str = Field(default="/data/hmi/logs", description="日志目录")
    LOG_FILE_LEVEL: str = Field(default="INFO", description="日志文件级别")
    LOG_FILE_MAX_SIZE: str = Field(default="10 MB", description="日志文件最大大小")
    LOG_FILE_BACKUP_COUNT: int = Field(default=2, description="日志文件保留数量")
    # 服务器配置
    HOST: str = Field(default="0.0.0.0", description="服务器地址")
    PORT: int = Field(default=5000, description="HTTP 服务器端口")
    API_V2_PREFIX: str = Field(default="/api/status-handler/v2", description="API v2 前缀")

    # Agent 配置
    AGENT_BASE_URL: str = Field(default="http://127.0.0.1", description="Agent 基础 URL")
    AGENT_PORT: int = Field(default=8000, description="Agent 端口")
    AGENT_CAPABILITIES_ENDPOINT: str = Field(
        default="/api/agent/v2/capabilities", description="Agent 能力端点"
    )
    HEARTBEAT_INTERVAL: int = Field(default=30, description="心跳间隔（秒）")
    HEARTBEAT_MAX_RETRIES: int = Field(default=3, description="Agent 主动上报最大重试次数")
    HEARTBEAT_RETRY_INTERVAL: int = Field(
        default=30, description="Agent 主动上报失败后的重试间隔（秒）"
    )
    # robot_info配置
    ROBOT_INFO_URL: str = Field(default="http://127.0.0.1", description="robot_info配置 基础 URL")
    ROBOT_INFO_ENDPOINT: str = Field(
        default="/mainApi/robotInfo/queryRobotInfo", description="robot_info配置 能力端点"
    )

    # 话题配置
    JOINT_STATES_TOPIC: str = Field(default="/agiros_joint_states", description="关节状态 ROS 话题")
    VR_STATUS_TOPIC: str = Field(default="/vr_status", description="VR 设备状态 ROS 话题")
    MACHINE_DATA_TOPIC: str = Field(default="/machine_data_topic", description="机器数据 ROS 话题")

    # CORS 配置
    CORS_ORIGINS: List[str] = Field(default=["*"], description="CORS 允许的来源")

    # 模块配置
    MODULES: Dict[str, Any] = Field(
        default_factory=lambda: Settings._load_modules_config(), description="模块配置"
    )

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", case_sensitive=False, extra="ignore"
    )

    @property
    def agent_url(self) -> str:
        """获取完整的 Agent URL。"""
        return f"{self.AGENT_BASE_URL}:{self.AGENT_PORT}{self.AGENT_CAPABILITIES_ENDPOINT}"

    @property
    def handler_name(self) -> str:
        """获取处理器名称用于注册。"""
        return self.APP_NAME

    @staticmethod
    def _load_modules_config() -> Dict[str, Any]:
        """加载 modules_config.yaml 配置文件。"""
        # 获取当前文件所在目录
        current_dir = os.path.dirname(os.path.abspath(__file__))
        # 构建 yaml 文件路径 (向上两级到 hmi-status 目录)
        yaml_path = os.path.join(current_dir, "../../config/modules_config.yaml")
        try:
            with open(yaml_path, "r", encoding="utf-8") as f:
                return yaml.safe_load(f)
        except FileNotFoundError:
            return {"modules": {}}
        except Exception:
            return {"modules": {}}


# 全局配置实例
settings = Settings()
