from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import yaml
from loguru import logger

from src.application.interfaces.external_services import AsyncHttpGateway, ProcessController
from src.core import error_codes
from src.core.config import load_topic_config, settings
from src.core.exceptions import AppException
from src.domain.enums import RecordingStatus
from src.domain.schemas import (
    CapabilityPayload,
    CollectOverRequest,
    CollectStartRequest,
    HealthCheckData,
    ModuleConfig,
    RecordingTask,
    RobotInfo,
    TopicEntry,
)


def normalize_machine_type(value: str | None) -> str:
    # 不同来源可能存在大小写和空白差异，统一后再参与配置匹配。
    return str(value or "").strip().upper()


def normalize_end_effector_type(value: str | None) -> str:
    # 兼容 LMG_90 和 LMG-90 这类命名差异。
    normalized = str(value or "").strip().upper().replace("_", "-")
    if not normalized:
        normalized = settings.compatibility.default_end_effector_type
    return normalized


class TopicResolver:
    """话题解析器：根据机型和末端执行器类型匹配对应的 ROS2 话题配置。"""

    def __init__(self) -> None:
        self._topic_config = load_topic_config()

    def resolve(self, machine_type: str, end_effector_type: str) -> list[TopicEntry]:
        """解析话题配置，返回该机型组合下需要录制的话题列表。"""
        # 优先按机型 + 末端执行器类型匹配，未命中时再回退 default。
        normalized_machine = normalize_machine_type(machine_type)
        normalized_ee = normalize_end_effector_type(end_effector_type)
        machine_config = self._lookup_machine(normalized_machine)
        if machine_config is None:
            raise AppException(
                error_codes.MACHINE_TYPE_NOT_CONFIGURED,
                f"No topic config found for machineType={normalized_machine}",
            )

        if self._is_flat_entry_config(machine_config):
            return self._build_entries(machine_config)

        entry_config = self._lookup_end_effector_config(machine_config, normalized_ee)
        if entry_config is None:
            raise AppException(
                error_codes.END_EFFECTOR_NOT_CONFIGURED,
                (
                    "No topic config found for "
                    f"machineType={normalized_machine}, endEffectorType={normalized_ee}"
                ),
            )

        return self._build_entries(entry_config)

    def _lookup_machine(self, machine_type: str) -> dict[str, Any] | None:
        """在配置中查找指定机型，忽略大小写和空白差异。"""
        for key, value in self._topic_config.items():
            if normalize_machine_type(key) == machine_type:
                return value
        return None

    @staticmethod
    def _is_flat_entry_config(machine_config: dict[str, Any]) -> bool:
        """判断是否为扁平配置（无末端执行器分层）。"""
        return all(isinstance(value, dict) and "topic" in value for value in machine_config.values())

    def _lookup_end_effector_config(
        self, machine_config: dict[str, Any], end_effector_type: str
    ) -> dict[str, Any] | None:
        """在机型配置中查找末端执行器子配置，找不到时回退到 default。"""
        for key, value in machine_config.items():
            if normalize_end_effector_type(key) == end_effector_type:
                return value
        return machine_config.get("default")

    @staticmethod
    def _build_entries(entry_config: dict[str, Any]) -> list[TopicEntry]:
        """将配置字典转换为 TopicEntry 对象列表。"""
        entries = []
        for name, raw in entry_config.items():
            entries.append(
                TopicEntry(
                    name=name,
                    topic=raw["topic"],
                    required=raw.get("required", True),
                    type=raw.get("type"),
                    description=raw.get("description"),
                )
            )
        return entries


class RobotInfoProvider:
    """机器人信息提供者：支持多来源获取机器人配置（HTTP、文件、话题、数据库）。"""

    def __init__(self, http_client: AsyncHttpGateway) -> None:
        self._http_client = http_client

    async def get_robot_info(self) -> RobotInfo:
        """按优先级依次尝试各数据源，返回第一个成功获取的机器人信息。"""
        last_error: Exception | None = None
        # 按优先级逐个尝试，保证后续扩展 topic/sqlite 时无需改调用方。
        for source in settings.robot_info.source_priority:
            try:
                if source == "http":
                    return await self._from_http()
                if source == "file":
                    return self._from_file()
                if source in {"topic", "sqlite"}:
                    logger.debug("robot info source {} 暂未实现，跳过", source)
                    continue
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                logger.warning("获取机器人信息失败，source={}, error={}", source, exc)

        raise AppException(
            error_codes.ROBOT_INFO_FETCH_FAILED,
            f"Failed to fetch robot info: {last_error or 'unknown error'}",
        )

    async def safe_get_robot_info(self) -> RobotInfo:
        """安全获取机器人信息，失败时返回空值兜底（用于能力上报场景）。"""
        try:
            return await self.get_robot_info()
        except AppException as exc:
            logger.warning("能力上报使用兜底 robotInfo，原因：{}", exc.message)
            return RobotInfo(
                machineType="",
                endEffectorType=normalize_end_effector_type(None),
                aid="",
            )

    async def _from_http(self) -> RobotInfo:
        """通过 HTTP 接口获取机器人信息。"""
        response = await self._http_client.get_json(
            settings.robot_info.http_url,
            timeout=settings.robot_info.request_timeout_seconds,
        )
        self._validate_http_response(response)
        data = response.get("data") or {}
        machine_type = self._compose_machine_type(data)
        end_effector_type = data.get("eeType")
        aid = data.get("dn") or data.get("aid") or ""
        return self._build_robot_info(machine_type, end_effector_type, aid)

    def _from_file(self) -> RobotInfo:
        """从本地 YAML 配置文件读取机器人信息。"""
        info_path = Path(settings.robot_info.tq_info_path)
        with info_path.open("r", encoding="utf-8") as file:
            payload = yaml.safe_load(file) or {}
        machine_type = payload.get("machineType") or payload.get("type") or payload.get("model")
        end_effector_type = payload.get("endEffectorType") or payload.get("ee_type")
        aid = payload.get("aid") or payload.get("dn") or ""
        return self._build_robot_info(machine_type, end_effector_type, aid)

    @staticmethod
    def _compose_machine_type(data: dict[str, Any]) -> str:
        """组装机型字符串，格式：categoryKey-productKey。"""
        category_key = str(data.get("categoryKey") or data.get("model") or "").strip()
        product_key = str(data.get("productKey") or "").strip()
        if category_key and product_key:
            return f"{category_key}-{product_key}"
        return category_key

    @staticmethod
    def _validate_http_response(response: dict[str, Any]) -> None:
        """校验 HTTP 响应的业务状态码，非成功时抛出异常。"""
        code = response.get("code")
        if code is None:
            return
        if code not in {0, 200, "0", "200"}:
            message = response.get("errorMsg") or response.get("msg") or "robot info request failed"
            raise ValueError(message)

    @staticmethod
    def _build_robot_info(machine_type: str | None, end_effector_type: str | None, aid: str | None) -> RobotInfo:
        """构建 RobotInfo 对象，进行字段标准化和校验。"""
        normalized_machine = normalize_machine_type(machine_type)
        normalized_ee = normalize_end_effector_type(end_effector_type)
        normalized_aid = str(aid or "").strip()
        if not normalized_machine:
            raise ValueError("machineType 为空")
        return RobotInfo(
            machineType=normalized_machine,
            endEffectorType=normalized_ee,
            aid=normalized_aid,
        )


class RecordingService:
    """录制服务：管理 ROS2 bag 采集任务的生命周期（开始、停止、状态查询）。"""

    def __init__(
        self,
        robot_info_provider: RobotInfoProvider,
        topic_resolver: TopicResolver,
        process_controller: ProcessController,
    ) -> None:
        self._robot_info_provider = robot_info_provider
        self._topic_resolver = topic_resolver
        self._process_controller = process_controller
        self._status = RecordingStatus.IDLE  # 状态机：IDLE/STARTING/RECORDING/STOPPING/ERROR
        self._task: RecordingTask | None = None  # 当前任务信息
        self._processes: dict[str, object] = {}  # entry_name -> subprocess.Popen
        self._lock = asyncio.Lock()  # 保证状态切换的原子性

    @property
    def status(self) -> RecordingStatus:
        return self._status

    @property
    def current_task(self) -> RecordingTask | None:
        return self._task

    async def start_recording(self, request: CollectStartRequest) -> None:
        """启动录制任务：获取机器人信息 -> 解析话题 -> 启动 ros2 bag 进程 -> 验证启动成功。"""
        async with self._lock:
            if self._status != RecordingStatus.IDLE:
                raise AppException(error_codes.ALREADY_RECORDING, "已有录制任务在执行")

            self._status = RecordingStatus.STARTING
            logger.info("开始采集，episodeId={}, localPath={}", request.episodeId, request.localPath)
            started_processes: dict[str, object] = {}

            try:
                robot_info = await self._robot_info_provider.get_robot_info()
                entries = self._topic_resolver.resolve(
                    robot_info.machineType,
                    robot_info.endEffectorType,
                )
                output_root = self._prepare_output_directory(request.localPath)

                # 保持每个 entry 一个 ros2 bag 进程，兼容 data-coordinator 目录约定。
                for entry in entries:
                    process = self._process_controller.start_recording_process(
                        topic=entry.topic,
                        output_path=str(output_root / entry.name),
                    )
                    started_processes[entry.name] = process

                # 等待子进程完成初始化，避免 ros2 命令秒退但接口已返回成功。
                await self._verify_started_processes(started_processes)

                self._processes = started_processes
                self._task = RecordingTask(
                    episodeId=request.episodeId,
                    localPath=request.localPath,
                    machineType=robot_info.machineType,
                    endEffectorType=robot_info.endEffectorType,
                    status=RecordingStatus.RECORDING,
                    processIds={name: process.pid for name, process in started_processes.items()},
                )
                self._status = RecordingStatus.RECORDING
                logger.info("采集已开始，processes={}", self._task.processIds)
            except AppException:
                self._rollback_start(started_processes)
                raise
            except Exception as exc:  # noqa: BLE001
                self._rollback_start(started_processes)
                raise AppException(error_codes.PROCESS_START_FAILED, f"启动录制失败: {exc}") from exc

    async def stop_recording(self, request: CollectOverRequest) -> None:
        """停止录制任务：校验 episodeId -> 发送 SIGTERM -> 等待进程退出 -> 清理状态。"""
        async with self._lock:
            if self._status != RecordingStatus.RECORDING or self._task is None:
                raise AppException(error_codes.NO_ACTIVE_RECORDING, "当前无录制任务")
            if request.episodeId != self._task.episodeId:
                raise AppException(error_codes.EPISODE_ID_MISMATCH, "episodeId 不匹配")

            self._status = RecordingStatus.STOPPING
            logger.info("结束采集，episodeId={}", request.episodeId)
            try:
                self._process_controller.stop_processes(
                    self._processes,
                    timeout_seconds=settings.record.stop_timeout_seconds,
                )
                self._processes = {}
                self._task = None
                self._status = RecordingStatus.IDLE
            except Exception as exc:  # noqa: BLE001
                self._status = RecordingStatus.ERROR
                raise AppException(error_codes.PROCESS_STOP_FAILED, f"停止录制失败: {exc}") from exc

    async def stop_recording_if_needed(self) -> None:
        """应用关闭时的清理钩子：无论状态如何，只要有进程就尝试停止。"""
        async with self._lock:
            if not self._processes:
                return
            logger.info("应用关闭，主动停止现有录制任务")
            self._process_controller.stop_processes(
                self._processes,
                timeout_seconds=settings.record.stop_timeout_seconds,
            )
            self._processes = {}
            self._task = None
            self._status = RecordingStatus.IDLE

    async def get_health_data(self) -> HealthCheckData:
        """返回健康检查响应数据。"""
        return HealthCheckData(
            handlerName=settings.app.name,
            host=settings.server.advertise_host,
            port=settings.server.port,
            baseUrl=settings.server.base_url,
            wsPort=None,
            wsBaseUrl="",
            modules={
                name: ModuleConfig.model_validate(module.model_dump())
                for name, module in settings.modules.items()
            },
        )

    async def build_capability_payload(self) -> CapabilityPayload:
        """构建能力上报载荷（用于后台任务向 Agent 定时上报）。"""
        report_host = settings.agent.capability_report_self_host or settings.server.advertise_host
        return CapabilityPayload(
            handlerName=settings.app.name,
            host=report_host,
            port=settings.server.port,
            baseUrl=settings.server.base_url,
            wsPort=None,
            wsBaseUrl="",
            modules={
                name: ModuleConfig.model_validate(module.model_dump())
                for name, module in settings.modules.items()
            },
        )

    def _prepare_output_directory(self, local_path: str) -> Path:
        """创建输出目录：{localPath}/record/，并阻止复用已有录制结果目录。"""
        output_root = Path(local_path).resolve() / settings.record.output_subdir
        if output_root.exists() and any(output_root.iterdir()):
            raise AppException(
                error_codes.PROCESS_START_FAILED,
                (
                    f"录制目录已存在历史数据: {output_root}。"
                    "请使用新的 localPath，或先清理旧的 record 目录后再重试"
                ),
            )
        output_root.mkdir(parents=True, exist_ok=True)
        return output_root

    async def _verify_started_processes(self, started_processes: dict[str, object]) -> None:
        """等待 1 秒后检查所有进程是否仍在运行，防止命令错误导致的秒退。"""
        await asyncio.sleep(1)
        exited_entries: list[str] = []
        for name, process in started_processes.items():
            if not self._process_controller.is_process_running(process):
                exited_entries.append(name)

        if exited_entries:
            raise AppException(
                error_codes.PROCESS_START_FAILED,
                f"录制子进程启动失败: {', '.join(exited_entries)}",
            )

    def _rollback_start(self, started_processes: dict[str, object]) -> None:
        """启动失败时的回滚操作：停止已创建的进程，重置状态为 IDLE。"""
        if started_processes:
            self._process_controller.stop_processes(
                started_processes,
                timeout_seconds=settings.record.stop_timeout_seconds,
            )
        self._processes = {}
        self._task = None
        self._status = RecordingStatus.IDLE
