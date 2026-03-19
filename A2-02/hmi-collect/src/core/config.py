from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

import yaml
from pydantic import BaseModel, Field


class ServerConfig(BaseModel):
    host: str = "0.0.0.0"
    port: int = 5000
    baseUrl: str = "/api/collector-handler/v2"
    handlerName: str = "collector"
    reload: bool = False


class AgentConfig(BaseModel):
    host: str = "127.0.0.1"
    port: int = 8000
    basePath: str = "/api/agent/v2"
    capabilitiesPath: str = "/capabilities"
    recordStatusPath: str = "/record_task/status"
    # 上报间隔时间（秒）；上报次数 -1 表示无限次
    reportIntervalSeconds: int = 1
    reportCount: int = 1
    timeoutSeconds: int = 10
    enabled: bool = True


class LoggingConfig(BaseModel):
    dir: str = "/data/hmi/logs"
    level: str = "INFO"
    maxSize: str = "10 MB"
    backupCount: int = 2


class Settings(BaseModel):
    server: ServerConfig = Field(default_factory=ServerConfig)
    agent: AgentConfig = Field(default_factory=AgentConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)

    @property
    def api_prefix(self) -> str:
        return self.server.baseUrl.rstrip("/")

    @property
    def handler_name(self) -> str:
        return self.server.handlerName

    def agent_base_url(self) -> str:
        return f"http://{self.agent.host}:{self.agent.port}{self.agent.basePath}".rstrip("/")


def _project_root() -> Path:
    # src/core/config.py -> src/core -> src -> project-root
    return Path(__file__).resolve().parents[2]


def load_settings(config_path: Optional[str] = None) -> Settings:
    root = _project_root()
    path = Path(config_path) if config_path else (root / "config" / "config.yaml")
    data: Dict[str, Any] = {}
    if path.exists():
        with path.open("r", encoding="utf-8") as f:
            loaded = yaml.safe_load(f) or {}
            if isinstance(loaded, dict):
                data = loaded
    return Settings.model_validate(data)


settings = load_settings()

