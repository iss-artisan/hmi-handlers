from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from typing import Any, Dict, Optional

from loguru import logger

from application.capability_store import CapabilityStore
from core.error_codes import CommonErrors
from core.exceptions import ServiceUnavailableException
from infrastructure.http_clients import ExternalClients
from infrastructure.http_clients import join_url
from shared.schemas import AgentRecordUpdateReq
from shared.schemas import CapabilityPayload


def now_ms() -> int:
    """获取当前毫秒时间戳（用于上报 Agent 的 begin/end 时间字段）。"""
    return int(time.time() * 1000)


@dataclass
class EpisodeState:
    """
    单次采集（episodeId）的运行态。

    说明：
    - 该状态只保存在内存中，用于实现“倒计时结束通知”和“采集时长结束自动 stop”等逻辑；
    - `countdown_task/end_task` 是 asyncio 任务句柄，便于提前结束时取消。
    """
    episode_id: int
    local_path: str
    countdown_s: int
    duration_s: int
    begin_time_ms: int
    countdown_end_time_ms: Optional[int] = None
    end_time_ms: Optional[int] = None
    stopped: bool = False
    countdown_task: Optional[asyncio.Task] = None
    end_task: Optional[asyncio.Task] = None
    # 下游结束采集下发失败时记录，用于上报给 Agent（errorCode/errorMsg）
    last_over_error: Optional[tuple[int, str]] = None


class CollectOrchestrator:
    """
    采集编排：
    - start：立即返回；后台异步调用 mcap/camera start；更新 agent；启动倒计时与采集总时长计时器
    - over：幂等；必要时调用 mcap/camera over；更新 agent 采集结束
    """

    def __init__(self, clients: ExternalClients, store: CapabilityStore):
        """
        - **clients**：对 Agent/下游的 HTTP 调用封装
        - **store**：下游能力上报缓存，用于动态获取 mcap/camera 的 host/port/baseUrl
        """
        self._clients = clients
        self._store = store
        self._lock = asyncio.Lock()
        self._episodes: Dict[int, EpisodeState] = {}

    async def start_collect(self, *, episode_id: int, local_path: str, countdown_s: int, duration_s: int) -> None:
        """
        开始采集的后台流程（由 API 层通过 create_task 异步触发）。

        关键行为：
        - 若 episodeId 已存在，按“以最新 start 为准”覆盖旧状态，并触发旧状态 stop（幂等/防重入）
        - 调用下游 mcap/camera 的 `/collect_start`
        - 更新 Agent 采集记录为“采集中”，并写入 beginTime
        - 启动两个计时器：
          - countdown 结束时：再次更新 Agent，写入 countdownEndTime
          - duration+countdown 结束时：自动 stop 下游并更新 Agent 为采集结束
        """
        logger.info(f"开始采集: episode_id={episode_id}, local_path={local_path}, countdown_s={countdown_s}, duration_s={duration_s}")
        begin = now_ms()
        state = EpisodeState(
            episode_id=episode_id,
            local_path=local_path,
            countdown_s=max(0, int(countdown_s)),
            duration_s=max(0, int(duration_s)),
            begin_time_ms=begin,
        )

        async with self._lock:
            # 覆盖旧任务：以最新 start 为准
            old = self._episodes.get(episode_id)
            if old:
                await self._stop_locked(old, reason="restart_start")
            self._episodes[episode_id] = state

        # 1) 并发调用下游 start
        #
        # 约定：只有“至少一个下游 start 成功”才认为本次采集真正开始，
        # 才会继续：
        # - 更新 Agent 采集记录为“采集中”
        # - 启动倒计时 / 总时长计时器
        started_any, start_err_code, start_err_msg = await self._call_downstream_start(state)
        if not started_any:
            logger.error(
                "no downstream started, skip timers/agent-update. episodeId={}", state.episode_id
            )
            # 下游未能启动：也要把统一错误码/信息上报给 Agent（如果 Agent 可达）
            end_ms = now_ms()
            await self._update_agent_collect_status(
                episode_id=episode_id,
                collect_status=4,
                begin_time_ms=state.begin_time_ms,
                countdown_end_ms=None,
                end_time_ms=end_ms,
                error_code=start_err_code,
                error_msg=start_err_msg,
            )
            return

        # 2) 通知 agent：采集中 + beginTime
        await self._update_agent_collect_status(
            episode_id=episode_id,
            collect_status=2,
            begin_time_ms=state.begin_time_ms,
            countdown_end_ms=None,
            end_time_ms=None,
            error_code=0,
            error_msg=None,
        )

        # 3) 启动倒计时任务
        if state.countdown_s > 0:
            state.countdown_task = asyncio.create_task(self._countdown_job(episode_id))

        # 4) 启动总时长结束任务（duration + countdown）
        total = state.duration_s + state.countdown_s
        if total > 0:
            state.end_task = asyncio.create_task(self._end_job(episode_id, total_s=total))

    async def over_collect(self, *, episode_id: int) -> None:
        """
        结束采集的后台流程（由 API 层通过 create_task 异步触发）。

        - 幂等：如果 episode 不存在，直接返回成功
        - 如果存在，则触发 stop（会停止下游并更新 Agent）
        """
        logger.info("用户结束采集")
        async with self._lock:
            state = self._episodes.get(episode_id)
            if not state:
                # 不存在也视为幂等成功：不抛错
                return
        logger.info(f"用户结束采集2")
        await self._stop_episode(episode_id, reason="api_collect_over")

    async def _call_downstream_start(self, state: EpisodeState) -> tuple[bool, int, str]:
        """
        调用下游开始采集接口。
        """
        payload = {"episodeId": state.episode_id, "localPath": state.local_path}

        failed: list[str] = []
        last_err_msg: str = ""

        async def _wrap(name: str, coro_factory) -> bool:
            try:
                await coro_factory()
                return True
            except Exception as e:
                logger.warning("downstream start failed: {} episodeId={} err={}", name, state.episode_id, e)
                failed.append(name)
                last_err_msg = str(e)
                return False

        mcap = await self._store.get_source_payload("hmi-acquire-mcap")
        camera = await self._store.get_source_payload("hmi-acquire-camera")

        results = await asyncio.gather(
            _wrap("mcap", lambda: self._post_to_downstream(mcap, "/collect_start", payload)),
            _wrap("camera", lambda: self._post_to_downstream(camera, "/collect_start", payload)),
        )
        started_any = any(results)
        if started_any:
            return True, 0, ""

        # 两个都失败时：区分“能力未上报”与“下游真实返回失败/网络失败”
        if mcap is None and camera is None:
            return False, CommonErrors.DOWNSTREAM_CAPABILITY_NOT_READY, "downstream capability not reported yet"
        return False, CommonErrors.DOWNSTREAM_START_FAILED, f"downstream start failed: {','.join(failed)} {last_err_msg}".strip()

    async def _call_downstream_over(self, state: EpisodeState) -> None:
        """
        调用下游结束采集接口。

        设计目标：
        - 对 mcap / camera 依次下发 `collect_over`；
        - 某个下游能力未上报时跳过并记录失败原因；
        - 某个下游 HTTP 失败时不中断另外一个下游的停止流程；
        - 失败信息汇总到 `state.last_over_error`，用于上报给 Agent。
        """
        logger.info("准备下发 downstream collect_over: episodeId={}", state.episode_id)
        payload = {"episodeId": state.episode_id}

        failed: list[str] = []
        last_err_msg: str = ""

        mcap = await self._store.get_source_payload("hmi-acquire-mcap")
        camera = await self._store.get_source_payload("hmi-acquire-camera")

        for name, downstream in (("mcap", mcap), ("camera", camera)):
            logger.info("开始下发 {} collect_over, episodeId={}, downstream={}", name, state.episode_id, downstream)
            try:
                if downstream is None:
                    logger.warning("下游 {} capability 未上报，跳过 collect_over, episodeId={}", name, state.episode_id)
                    failed.append(name)
                    last_err_msg = f"{name} capability not reported"
                    continue
                await self._post_to_downstream(downstream, "/collect_over", payload)
                logger.info("{} collect_over 下发成功, episodeId={}", name, state.episode_id)
            except Exception as e:
                logger.error(
                    "downstream over failed: {} episodeId={} err={} type={}",
                    name,
                    state.episode_id,
                    e,
                    type(e).__name__,
                )
                failed.append(name)
                last_err_msg = str(e)

        # 如果 stop 下游失败，把错误码/信息带到 episode 状态上，供后续上报 Agent 使用
        if failed:
            state.last_over_error = (
                CommonErrors.DOWNSTREAM_OVER_FAILED,
                f"downstream over failed: {','.join(failed)} {last_err_msg}".strip(),
            )
            logger.warning(
                "下发 collect_over 存在失败下游，episodeId={} failed={} last_err={}",
                state.episode_id,
                failed,
                last_err_msg,
            )
        else:
            logger.info("下发 collect_over 全部成功，episodeId={}", state.episode_id)

    async def _post_to_downstream(
        self, downstream: CapabilityPayload | None, path: str, payload: Dict[str, Any]
    ) -> None:
        """
        使用下游 capability 动态拼 URL 并发起 POST。

        - downstream 未上报时抛异常，由上层 wrap 记录 warning（不影响主流程继续运行）
        """
        logger.info(
            ">>> 进入 _post_to_downstream path={} payload_episodeId={}",
            path,
            payload.get("episodeId"),
        )
        if not downstream:
            logger.warning(
                "下游 capability 未上报，无法下发，path={} payload_episodeId={}",
                path,
                payload.get("episodeId"),
            )
            # 统一异常：下游尚未上报能力（地址未知，无法下发）
            raise ServiceUnavailableException(
                message="downstream capability not reported yet",
                data={"path": path, "payload": payload},
            )
        base = _capability_base_url(downstream)
        url = join_url(base, path)
        logger.info(
            "向下游发送 POST: url={} payload={} downstream_host={} downstream_port={}",
            url, payload, downstream.host, downstream.port
        )
        
        try:
            logger.info("即将调用 clients.post_json, url={}", url)
            # 使用 shield 保护下游请求，避免上层 task 被取消时中断正在进行的 HTTP 调用
            response = await asyncio.shield(self._clients.post_json(url, payload))
            logger.info(
                "下游 POST 响应：url={} response={} status={}",
                url, response, "success" if response else "empty"
            )
            logger.info("<<< _post_to_downstream 完成，url={}", url)
        except asyncio.CancelledError as e:
            # 上层任务已被取消时，这里记录日志但不向上抛出，
            # 以保证当前下游调用完成后，后续下游仍有机会执行 collect_over。
            logger.error("下游 POST 被取消：url={} err={} type={}", url, e, type(e).__name__)
            return
        except asyncio.TimeoutError as e:
            logger.error("下游 POST 请求超时：url={} err={} type={}", url, e, type(e).__name__)
            raise
        except Exception as e:
            logger.error("下游 POST 请求失败：url={} err={} type={}", url, e, type(e).__name__)
            raise

    async def shutdown(self) -> None:
        """应用关闭时的收尾：尽量停止所有仍在运行的 episode。"""
        async with self._lock:
            episode_ids = list(self._episodes.keys())
        for episode_id in episode_ids:
            try:
                await self._stop_episode(episode_id, reason="app_shutdown")
            except Exception as e:
                logger.warning("shutdown stop_episode failed. episodeId={} err={}", episode_id, e)

    async def _countdown_job(self, episode_id: int) -> None:
        """倒计时结束任务：更新 Agent 的 countdownEndTime。"""
        async with self._lock:
            state = self._episodes.get(episode_id)
            if not state or state.stopped:
                return
            countdown_s = state.countdown_s
            begin_ms = state.begin_time_ms

        try:
            await asyncio.sleep(countdown_s)
        except asyncio.CancelledError:
            return

        # 记录“实际倒计时结束时刻”的毫秒时间戳（不使用 begin+countdown 的计算值）
        countdown_end = now_ms()
        async with self._lock:
            state = self._episodes.get(episode_id)
            if not state or state.stopped:
                return
            state.countdown_end_time_ms = countdown_end
        logger.info(f"倒计时结束: {countdown_end}")
        await self._update_agent_collect_status(
            episode_id=episode_id,
            collect_status=2,
            begin_time_ms=begin_ms,
            countdown_end_ms=countdown_end,
            end_time_ms=None,
            error_code=0,
            error_msg=None,
        )

    async def _end_job(self, episode_id: int, *, total_s: int) -> None:
        """采集总时长结束任务：触发 stop。"""
        try:
            await asyncio.sleep(total_s)
        except asyncio.CancelledError:
            return
        await self._stop_episode(episode_id, reason="timer_end")

    async def _stop_episode(self, episode_id: int, *, reason: str) -> None:
        """
        停止采集（核心幂等 stop）。

        - 首次 stop：标记 stopped、取消计时器、调用下游 collect_over、更新 Agent 采集结束
        - 重复 stop：不会再次取消/重复 stop 下游（但仍会按当前实现继续走后续逻辑）
        """
        async with self._lock:
            state = self._episodes.get(episode_id)
            if not state:
                return
            if state.stopped:
                # 已停止则只做一次 agent 更新幂等补偿
                pass
            else:
                state.stopped = True
                state.end_time_ms = now_ms()
                # 取消计时任务：避免当前正在执行的任务自我取消导致后续逻辑被中断
                current_task = asyncio.current_task()
                for t in [state.countdown_task, state.end_task]:
                    if t and not t.done() and t is not current_task:
                        t.cancel()
        # 先停止下游采集
        await self._call_downstream_over(state)
        # 再更新 agent：采集结束（准备预处理）
        err_code, err_msg = (state.last_over_error or (0, None))
        await self._update_agent_collect_status(
            episode_id=episode_id,
            collect_status=4,
            begin_time_ms=state.begin_time_ms,
            countdown_end_ms=state.countdown_end_time_ms,
            end_time_ms=state.end_time_ms,
            error_code=err_code,
            error_msg=err_msg,
        )
        # 采集停止并完成上报后，清理内存态 episode，避免长时间运行导致内存持续增长。
        async with self._lock:
            self._episodes.pop(episode_id, None)

        logger.info("采集停止 episodeId={} reason={}, end_time_ms={}", episode_id, reason, state.end_time_ms)

    async def _stop_locked(self, state: EpisodeState, *, reason: str) -> None:
        """
        在持有 lock 的情况下停止旧 episode（用于"新的 start 覆盖旧 start"场景）。

        这里用 create_task 异步触发下游 stop 与 Agent 更新，避免在锁内执行网络 IO。
        """
        # 假定外部已持有 lock
        if state.stopped:
            return
        state.stopped = True
        state.end_time_ms = now_ms()
        for t in [state.countdown_task, state.end_task]:
            if t and not t.done():
                t.cancel()
        
        # 创建异步任务并记录，便于追踪任务执行情况
        over_task = asyncio.create_task(self._call_downstream_over(state))
        update_task = asyncio.create_task(
            self._update_agent_collect_status(
                episode_id=state.episode_id,
                collect_status=4,
                begin_time_ms=state.begin_time_ms,
                countdown_end_ms=state.countdown_end_time_ms,
                end_time_ms=state.end_time_ms,
                error_code=state.last_over_error[0] if state.last_over_error else 0,
                error_msg=state.last_over_error[1] if state.last_over_error else None,
            )
        )
        
        # 为任务添加异常回调，防止未捕获异常导致任务静默失败
        def _task_done_callback(task: asyncio.Task) -> None:
            if task.exception() is not None:
                logger.error("异步任务执行异常：task={} err={}", task.get_name(), task.exception())
        
        over_task.add_done_callback(_task_done_callback)
        update_task.add_done_callback(_task_done_callback)

        # 覆盖 start 的场景：旧 episode 不需要继续保留在内存里（由新的 episode 取代）。
        self._episodes.pop(state.episode_id, None)
        logger.info("episode force-stopped. episodeId={} reason={}", state.episode_id, reason)

    async def _update_agent_collect_status(
        self,
        *,
        episode_id: int,
        collect_status: int,
        begin_time_ms: Optional[int],
        countdown_end_ms: Optional[int],
        end_time_ms: Optional[int],
        error_code: Optional[int],
        error_msg: Optional[str],
    ) -> None:
        """封装一次 Agent 采集记录状态更新（失败只记录 warning，不抛出影响主流程）。"""
        collect_info = {}
        if begin_time_ms is not None:
            collect_info["beginTime"] = begin_time_ms
        if countdown_end_ms is not None:
            collect_info["countdownEndTime"] = countdown_end_ms
        if end_time_ms is not None:
            collect_info["endTime"] = end_time_ms

        req = AgentRecordUpdateReq(
            episodeId=episode_id,
            statusInfo={"collectStatus": collect_status},
            collectInfo=collect_info or None,
            errorCode=error_code,
            errorMsg=error_msg,
        )
        try:
            await self._clients.put_agent_record_status(req.model_dump(exclude_none=True))
        except Exception as e:
            logger.warning("update agent record failed. episodeId={} err={}", episode_id, e)


def _capability_base_url(cap: CapabilityPayload) -> str:
    """把下游能力上报里的 host/port/baseUrl 拼成 base url。"""
    return f"http://{cap.host}:{cap.port}{cap.baseUrl}".rstrip("/")

