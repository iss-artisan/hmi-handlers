from __future__ import annotations

import os
import signal
import subprocess
import sys
from pathlib import Path

from loguru import logger


class RosbagProcessManager:
    def __init__(self, storage: str = "mcap", env_setup_script: str | None = None) -> None:
        self._storage = storage
        self._env_setup_script = env_setup_script

    def start_recording_process(self, topic: str, output_path: str):
        # 输出目录保持 record/<entry_name> 结构，兼容下游 data-coordinator。
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)

        kwargs = {
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
        }
        if sys.platform == "win32":
            command = ["ros2", "bag", "record", "-s", self._storage, topic, "-o", output_path]
            kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
            logger.info("启动录制命令：{}", " ".join(command))
        else:
            command = self._build_linux_command(topic, output_path)
            kwargs["preexec_fn"] = os.setsid
            kwargs["shell"] = True
            logger.info("启动录制命令：{}", command)

        process = subprocess.Popen(command, **kwargs)
        logger.info("录制进程已启动，pid={}, topic={}", process.pid, topic)
        return process

    def _build_linux_command(self, topic: str, output_path: str) -> str:
        base_command = f"ros2 bag record -s {self._storage} {topic} -o {output_path}"
        if not self._env_setup_script:
            return base_command
        return f"bash -lc 'source {self._env_setup_script} && {base_command}'"

    @staticmethod
    def is_process_running(process: object) -> bool:
        return getattr(process, "poll")() is None

    def stop_processes(self, processes: dict[str, object], timeout_seconds: int) -> None:
        for name, process in processes.items():
            if process.poll() is not None:
                logger.warning("录制进程已退出，entry={}, pid={}", name, process.pid)
                continue

            logger.info("停止录制进程，entry={}, pid={}", name, process.pid)
            if sys.platform == "win32":
                process.terminate()
            else:
                os.killpg(os.getpgid(process.pid), signal.SIGTERM)

        for name, process in processes.items():
            try:
                process.wait(timeout=timeout_seconds)
            except subprocess.TimeoutExpired:
                logger.warning("录制进程超时未退出，强制结束，entry={}, pid={}", name, process.pid)
                if sys.platform == "win32":
                    process.kill()
                else:
                    os.killpg(os.getpgid(process.pid), signal.SIGKILL)
                    process.wait(timeout=3)
