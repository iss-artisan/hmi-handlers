import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field


class AppConfig(BaseModel):
    name: str = "hmi-acquire-mcap"
    version: str = "2.0.0"
    description: str = "MCAP 采集服务"
    debug: bool = False
    enable_docs: bool = True


class ServerConfig(BaseModel):
    host: str = "0.0.0.0"
    advertise_host: str = "127.0.0.1"
    port: int = 50004
    reload: bool = False
    base_url: str = "/api/hmi-acquire-mcap/v2/"

    @property
    def route_prefix(self) -> str:
        return self.base_url.rstrip("/")


class LoggingConfig(BaseModel):
    level: str = "INFO"
    file_path: str = "/data/hmi/logs"
    rotation: str = "10 MB"
    retention: int = 3


class CorsConfig(BaseModel):
    origins: list[str] = Field(default_factory=lambda: ["*"])
    allow_credentials: bool = False
    allow_methods: list[str] = Field(default_factory=lambda: ["*"])
    allow_headers: list[str] = Field(default_factory=lambda: ["*"])


class AgentConfig(BaseModel):
    capability_report_url: str
    capability_report_self_host: str | None = None
    report_interval_seconds: int = 1
    request_timeout_seconds: int = 5


class RobotInfoConfig(BaseModel):
    source_priority: list[str] = Field(default_factory=lambda: ["http", "file"])
    http_url: str
    request_timeout_seconds: int = 3
    sqlite_path: str | None = None
    tq_info_path: str


class PathsConfig(BaseModel):
    topic_config: str


class RecordConfig(BaseModel):
    storage: str = "mcap"
    output_subdir: str = "record"
    stop_timeout_seconds: int = 10
    env_setup_script: str | None = None


class CompatibilityConfig(BaseModel):
    default_end_effector_type: str = "LMG-90"
    normalize_end_effector_dash: bool = True


class ModuleItemConfig(BaseModel):
    support: bool = True
    config: list[dict[str, Any]] = Field(default_factory=list)


class Settings(BaseModel):
    app: AppConfig
    server: ServerConfig
    logging: LoggingConfig
    cors: CorsConfig
    agent: AgentConfig
    robot_info: RobotInfoConfig
    paths: PathsConfig
    record: RecordConfig
    compatibility: CompatibilityConfig
    modules: dict[str, ModuleItemConfig] = Field(default_factory=dict)
    project_root: Path

    @property
    def topic_config_path(self) -> Path:
        path = Path(self.paths.topic_config)
        if path.is_absolute():
            return path
        return (self.project_root / path).resolve()


def _default_config_path() -> Path:
    return (Path(__file__).resolve().parents[2] / "scripts" / "config" / "config.yaml").resolve()


def _load_yaml(config_path: Path) -> dict[str, Any]:
    with config_path.open("r", encoding="utf-8") as file:
        return yaml.safe_load(file) or {}


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    config_value = os.getenv("HMI_ACQUIRE_MCAP_CONFIG")
    config_path = Path(config_value).resolve() if config_value else _default_config_path()
    raw_config = _load_yaml(config_path)
    raw_config["project_root"] = config_path.parent.parent.parent.resolve()
    return Settings.model_validate(raw_config)


@lru_cache(maxsize=1)
def load_topic_config() -> dict[str, Any]:
    settings = get_settings()
    with settings.topic_config_path.open("r", encoding="utf-8") as file:
        return json.load(file)


settings = get_settings()
