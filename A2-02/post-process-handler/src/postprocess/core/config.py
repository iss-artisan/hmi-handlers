from typing import List, Optional
from pydantic_settings import BaseSettings
from pydantic import AnyHttpUrl, validator


class Settings(BaseSettings):
    """应用配置类"""

    # 应用配置
    APP_NAME: str = "Post-Process Handler"
    APP_VERSION: str = "2.0.0"
    APP_DESCRIPTION: str = "后处理服务处理器"
    DEBUG: bool = False

    # 服务器配置
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    WORKERS: int = 4
    RELOAD: bool = False

    # API配置
    API_V2_PREFIX: str = "/api/post-process-handler/v2"

    # 跨域配置
    # ALLOWED_HOSTS: List[str] = ["*"]
    # CORS_ORIGINS: List[str] = ["*"]

    # 路径配置
    DEFAULT_LOCAL_PATH: str = "/data/shucai"
    DEFAULT_CHECK_PATH: str = "/data/check"
    DEFAULT_ALGORITHM_PATH: str = "/data/algorithm"

    # 任务配置
    MAX_CONCURRENT_TASKS: int = 10
    TASK_TIMEOUT_SECONDS: int = 3600

    # 日志配置
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: str = "json"

    # agent配置
    AGENT_URL: str = "http://10.56.234.123/api/agent/v2"
    AGENT_REPORT_URI: str = "record_task/status"
    AGENT_CAPABILITIES_URI: str = "capabilities"
    AGENT_TIMEOUT_SECONDS: int = 30

    # @validator("CORS_ORIGINS", pre=True)
    # def parse_cors_origins(cls, v):
    #     if isinstance(v, str):
    #         return [origin.strip() for origin in v.split(",")]
    #     return v

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()