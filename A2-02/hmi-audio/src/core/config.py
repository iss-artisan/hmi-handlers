"""Configuration - 配置管理"""

from typing import Dict, List
from pathlib import Path
from loguru import logger


class Settings:
    """应用配置类（基于 config.yaml）"""

    # ==================== 应用配置 ====================
    APP_NAME: str = "hmi-broadcast"
    APP_VERSION: str = "2.0.0"
    APP_DESCRIPTION: str = "HMI语音播报服务"
    APP_DEBUG: bool = False
    APP_ENABLE_DOCS: bool = True

    # 服务器配置
    HOST: str = "0.0.0.0"
    PORT: int = 8080
    RELOAD: bool = False
    API_PREFIX: str = "/api"

    # CORS 配置
    CORS_ORIGINS: List[str] = ["*"]
    CORS_ALLOW_CREDENTIALS: bool = False
    CORS_ALLOW_METHODS: List[str] = ["*"]
    CORS_ALLOW_HEADERS: List[str] = ["*"]

    # WebSocket 配置
    WS_URI: str = "ws://127.0.0.1:12222/ws/api"
    WS_API_KEY: str = ""
    WS_TOPICS: str = "hospital"
    WS_RECONNECT_INTERVAL: int = 5
    WS_MAX_RETRIES: int = -1

    # 日志配置
    LOG_LEVEL: str = "INFO"
    LOG_FILE_PATH: str = "/data/hmi/logs"
    LOG_ROTATION: str = "10 MB"
    LOG_RETENTION: int = 2

    # TTS 配置
    TTS_DEFAULT_VOLUME: int = 100
    TTS_REQUEST_TIMEOUT: int = 30

    # 能力上报配置（上报次数 -1 表示无限次；上报间隔单位秒）
    CAPABILITY_REPORT_ENABLED: bool = False
    AGENT_CAPABILITY_REPORT_COUNT: int = -1
    CAPABILITY_REPORT_INTERVAL: int = 60
    CAPABILITY_REPORT_TIMEOUT: int = 10
    CAPABILITY_AGENT_IP: str = ""
    CAPABILITY_AGENT_PORT: int = 8080
    CAPABILITY_REPORT_URL: str = "/api/agent/v2/capabilities"
    CAPABILITY_SELF_IP: str = ""
    CAPABILITY_SELF_PORT: int = 8080

    # 业务配置
    VOICE_ANNOUNCEMENTS: Dict[str, str] = {}
    MODULES: Dict = {}

    def __init__(self, config_path: str | None = None):
        """初始化配置"""
        self.load_yaml_config(config_path)

    def load_yaml_config(self, config_path: str | None = None):
        """从 YAML 文件加载配置"""
        import yaml

        if config_path is None:
            current_dir = Path(__file__).parent.parent.parent
            config_path = current_dir / "config" / "config.yaml"

        try:
            with open(config_path, "r", encoding="utf-8") as f:
                yaml_config = yaml.safe_load(f)
            logger.info(f"YAML配置文件加载成功: {config_path}")

            if yaml_config:
                self._apply_yaml_config(yaml_config)
        except FileNotFoundError:
            logger.error(f"YAML配置文件未找到: {config_path}")
        except yaml.YAMLError as e:
            logger.error(f"YAML配置文件格式错误: {e}")

    def _apply_yaml_config(self, yaml_config: dict):
        """应用 YAML 配置"""
        # 应用配置
        app_config = yaml_config.get("app", {})
        if "name" in app_config:
            self.APP_NAME = app_config["name"]
        if "version" in app_config:
            self.APP_VERSION = app_config["version"]
        if "debug" in app_config:
            self.APP_DEBUG = app_config["debug"]

        # 服务器配置
        server_config = yaml_config.get("server", {})
        if "host" in server_config:
            self.HOST = server_config["host"]
        if "port" in server_config:
            self.PORT = server_config["port"]
        if "reload" in server_config:
            self.RELOAD = server_config["reload"]
        if "api_prefix" in server_config:
            self.API_PREFIX = server_config["api_prefix"]

        # CORS 配置
        cors_config = yaml_config.get("cors", {})
        if "origins" in cors_config:
            self.CORS_ORIGINS = cors_config["origins"]
        if "allow_credentials" in cors_config:
            self.CORS_ALLOW_CREDENTIALS = cors_config["allow_credentials"]
        if "allow_methods" in cors_config:
            self.CORS_ALLOW_METHODS = cors_config["allow_methods"]
        if "allow_headers" in cors_config:
            self.CORS_ALLOW_HEADERS = cors_config["allow_headers"]

        # WebSocket 配置
        ws_config = yaml_config.get("websocket", {})
        if "uri" in ws_config:
            self.WS_URI = ws_config["uri"]
        if "headers" in ws_config:
            self.WS_API_KEY = ws_config["headers"].get("x-api-key", "")
            self.WS_TOPICS = ws_config["headers"].get("x-topics", "hospital")
        if "reconnect_interval" in ws_config:
            self.WS_RECONNECT_INTERVAL = ws_config["reconnect_interval"]
        if "max_retries" in ws_config:
            self.WS_MAX_RETRIES = ws_config["max_retries"]

        # 日志配置
        log_config = yaml_config.get("logging", {})
        if "level" in log_config:
            self.LOG_LEVEL = log_config["level"]
        if "file_path" in log_config:
            self.LOG_FILE_PATH = log_config["file_path"]
        if "rotation" in log_config:
            self.LOG_ROTATION = log_config["rotation"]
        if "retention" in log_config:
            self.LOG_RETENTION = log_config["retention"]

        # TTS 配置
        tts_config = yaml_config.get("tts", {})
        if "default_volume" in tts_config:
            self.TTS_DEFAULT_VOLUME = tts_config["default_volume"]
        if "request_timeout" in tts_config:
            self.TTS_REQUEST_TIMEOUT = tts_config["request_timeout"]

        # Agent 客户端配置
        agent_config = yaml_config.get("agent", {})
        if "ip" in agent_config:
            self.AGENT_IP = agent_config["ip"]
        if "port" in agent_config:
            self.AGENT_PORT = agent_config["port"]
        if "request_timeout" in agent_config:
            self.AGENT_REQUEST_TIMEOUT = agent_config["request_timeout"]
        if "capability_report_url" in agent_config:
            self.AGENT_CAPABILITY_REPORT_URL = agent_config["capability_report_url"]
        if "capability_report_interval" in agent_config:
            self.AGENT_CAPABILITY_REPORT_INTERVAL = agent_config["capability_report_interval"]
        if "capability_report_count" in agent_config:
            self.AGENT_CAPABILITY_REPORT_COUNT = agent_config["capability_report_count"]

        # 业务配置
        if "voice_announcements" in yaml_config:
            self.VOICE_ANNOUNCEMENTS = yaml_config["voice_announcements"]
        if "modules" in yaml_config:
            self.MODULES = yaml_config["modules"]


# 全局配置实例
settings = Settings()
