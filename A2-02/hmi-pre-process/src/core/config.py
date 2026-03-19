from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel


class _YamlConfig(BaseModel):
    """内部使用：映射 app.yaml 结构，不直接暴露给业务代码。"""

    class Server(BaseModel):
        host: str = "0.0.0.0"
        port: int = 5000
        baseUrl: str = "/api/pre-process-handler/v2"
        handlerName: str = "pre-process-handler"
        reload: bool = True

    class Agent(BaseModel):
        host: str = "127.0.0.1"
        port: int = 8000
        basePath: str = "/api/agent/v2"
        capabilitiesPath: str = "/capabilities"
        recordStatusPath: str = "/record_task/status"
        reportIntervalSeconds: float = 1.0
        # 上报次数：>0 表示固定次数；-1 表示无限次
        reportTimes: int = 3
        timeoutSeconds: float = 3.0
        enabled: bool = True

    class RobotInfo(BaseModel):
        host: str = "127.0.0.1"
        port: int = 81
        path: str = "/mainApi/robotInfo/queryRobotInfo"
        timeoutSeconds: float = 1.5

    class Mcap(BaseModel):
        mappingFile: str = "config/mcap_mapping.yaml"
        enableGripper: bool = True

    class Logging(BaseModel):
        dir: Path = Path("/data/hmi/logs")
        level: str = "DEBUG"
        maxSize: str = "10 MB"
        backupCount: int = 2

    class Modules(BaseModel):
        class PreProcess(BaseModel):
            support: bool = True
            config: list = []

        preProcess: PreProcess = PreProcess()

    server: Server = Server()
    agent: Agent = Agent()
    robotInfo: RobotInfo = RobotInfo()
    mcap: Mcap = Mcap()
    logging: Logging = Logging()
    modules: Modules = Modules()


def _load_yaml_config() -> _YamlConfig:
    """从 config/app.yaml 读取原始配置（如果不存在则使用默认值）。"""
    root = Path(__file__).resolve().parents[2]
    path = root / "config" / "app.yaml"
    if not path.exists():
        return _YamlConfig()
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return _YamlConfig.model_validate(data)


_YAML_CFG = _load_yaml_config()


class Settings(BaseModel):
    """应用配置（统一入口），只从 config/app.yaml 读取。"""

    # 应用基础
    APP_NAME: str = "pre-process-handler"
    APP_VERSION: str = "2.0.0"
    DEBUG: bool = True

    # 服务器配置
    HOST: str = _YAML_CFG.server.host
    PORT: int = _YAML_CFG.server.port
    API_PREFIX: str = _YAML_CFG.server.baseUrl
    HANDLER_NAME: str = _YAML_CFG.server.handlerName
    RELOAD: bool = _YAML_CFG.server.reload

    # Agent 配置
    AGENT_HOST: str = _YAML_CFG.agent.host
    AGENT_PORT: int = _YAML_CFG.agent.port
    AGENT_BASE_PATH: str = _YAML_CFG.agent.basePath
    AGENT_CAPABILITIES_PATH: str = _YAML_CFG.agent.capabilitiesPath
    AGENT_RECORD_STATUS_PATH: str = _YAML_CFG.agent.recordStatusPath
    AGENT_REPORT_INTERVAL_SECONDS: float = _YAML_CFG.agent.reportIntervalSeconds
    AGENT_REPORT_TIMES: int = _YAML_CFG.agent.reportTimes
    AGENT_TIMEOUT_SECONDS: float = _YAML_CFG.agent.timeoutSeconds
    AGENT_ENABLED: bool = _YAML_CFG.agent.enabled

    # RobotInfo 配置
    ROBOTINFO_HOST: str = _YAML_CFG.robotInfo.host
    ROBOTINFO_PORT: int = _YAML_CFG.robotInfo.port
    ROBOTINFO_PATH: str = _YAML_CFG.robotInfo.path
    ROBOTINFO_TIMEOUT_SECONDS: float = _YAML_CFG.robotInfo.timeoutSeconds

    # Mcap 配置
    MCAP_MAPPING_FILE: str = _YAML_CFG.mcap.mappingFile
    MCAP_ENABLE_GRIPPER: bool = _YAML_CFG.mcap.enableGripper

    # 杂项 / 日志
    BASE_DIR: str = str(Path(__file__).resolve().parents[2])
    LOG_DIR: Path = _YAML_CFG.logging.dir
    LOG_FILE_LEVEL: str = _YAML_CFG.logging.level
    LOG_FILE_MAX_SIZE: str = _YAML_CFG.logging.maxSize
    LOG_FILE_BACKUP_COUNT: int = _YAML_CFG.logging.backupCount

    # 模块能力（用于 capabilities 上报/health_check 返回）
    MODULES: dict = _YAML_CFG.modules.model_dump()

    @property
    def AGENT_BASE_URL(self) -> str:
        return (
            f"http://{self.AGENT_HOST}:{self.AGENT_PORT}{self.AGENT_BASE_PATH}".rstrip(
                "/"
            )
        )


settings = Settings()
