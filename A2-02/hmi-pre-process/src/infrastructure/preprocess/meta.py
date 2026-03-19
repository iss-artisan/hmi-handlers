from __future__ import annotations

import json
import os
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Dict

from loguru import logger

from shared.robot_info import get_machine_info


class Status:
    PROCESSING = 5
    FAILURE = 6
    SUCCESS = 7


def update_process_result(record_path: str, status: int) -> None:
    """更新预处理状态到 meta_info.json。"""
    meta_info_path = os.path.join(record_path, "meta_info.json")
    meta = json.loads(Path(meta_info_path).read_text(encoding="utf-8"))
    meta["status"] = status
    Path(meta_info_path).write_text(json.dumps(meta, indent=4), encoding="utf-8")
    logger.info(f"更新预处理状态成功 record_path={record_path}, status={status}")


def calculate_folder_size(record_path: str) -> int:
    """统计目录下所有文件大小，并写回 meta_info.json。"""
    total = 0
    for dirpath, _, filenames in os.walk(record_path):
        for filename in filenames:
            filepath = os.path.join(dirpath, filename)
            if os.path.isfile(filepath):
                total += os.path.getsize(filepath)
    meta_path = Path(record_path) / "meta_info.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["file_size"] = total
    meta_path.write_text(json.dumps(meta, indent=4), encoding="utf-8")
    logger.info(f"统计文件大小完成 record_path={record_path}, file_size={total}")
    return total


def _load_camera_config(robot_type: str) -> Dict:
    """根据机器人类型加载相机配置。"""
    from .paths import CAMERA_JSON_FILE  # 延迟导入避免循环

    try:
        camera_config = json.loads(Path(CAMERA_JSON_FILE).read_text(encoding="utf-8"))
        camera_config = camera_config.get(robot_type, {})
    except Exception:
        return {
            "camera_list": [],
            "camera_type": [],
            "camera_fps": [],
            "sensor_type": [],
        }

    camera_list = list(camera_config.keys())
    return {
        "camera_list": camera_list,
        "camera_type": [camera_config[c]["camera_type"] for c in camera_list],
        "camera_fps": [float(camera_config[c]["camera_fps"]) for c in camera_list],
        "sensor_type": [camera_config[c]["sensor_type"] for c in camera_list],
    }


def create_meta_info(record_path: str, collect_data: dict) -> None:
    """创建并写入 meta_info.json。"""
    begin_ms = collect_data.get("begin_time_ms")
    end_ms = collect_data.get("end_time_ms")
    countdown_end_ms = collect_data.get("countdown_end_time_ms")

    begin_time_s = (
        (Decimal(str(begin_ms)) / Decimal("1000"))
        if begin_ms is not None
        else Decimal("0")
    )
    clip_end_time_s = (
        (Decimal(str(end_ms)) / Decimal("1000")) if end_ms is not None else Decimal("0")
    )
    clip_start_time_s = (
        (Decimal(str(countdown_end_ms)) / Decimal("1000"))
        if countdown_end_ms is not None
        else Decimal("0")
    )

    duration = (
        clip_end_time_s - begin_time_s
        if (end_ms is not None and begin_ms is not None)
        else Decimal("0")
    )
    # 保留小数点后 7 位（与 clip_* 字段一致）
    duration_s = duration.quantize(Decimal("0.0000000"), rounding=ROUND_HALF_UP)

    info = get_machine_info()
    robot_type = info.get("machineType") or ""
    ee_type = info.get("endEffectorType") or ""
    aid = info.get("aid") or ""

    camera_config = _load_camera_config(robot_type)

    Path(record_path).mkdir(parents=True, exist_ok=True)
    meta_path = Path(record_path) / "meta_info.json"
    meta = {
        "status": Status.PROCESSING,
        "duration": str(duration_s),
        "clip_end_time": f"{float(clip_end_time_s):.7f}",
        "clip_start_time": f"{float(clip_start_time_s):.7f}",
        "robot_type": robot_type,
        "AID": aid,
        "version": "",
        "author": "",
        "sensor_type": camera_config["sensor_type"],
        "camera_list": camera_config["camera_list"],
        "camera_type": camera_config["camera_type"],
        "camera_fps": camera_config["camera_fps"],
        "is_aligned": False,
        "ee_type": ee_type,
        "md5": {},
        "integrity": {"integrity": True, "reason": ""},
        "fps": {},
        "task_id": collect_data.get("task_id"),
        "job_id": collect_data.get("job_id"),
        "combo": [],
        "text": collect_data.get("text"),
        "create_time": datetime.fromtimestamp(float(begin_time_s)).strftime(
            "%Y-%m-%d %H:%M:%S"
        )
        if begin_ms is not None
        else "",
        "file_size": 0.0,
        "episode_id": collect_data.get("episode_id"),
    }
    meta_path.write_text(json.dumps(meta, indent=4), encoding="utf-8")
    logger.info(
        "创建meta_info.json成功 "
        f"record_path={record_path}, robot_type={robot_type}, ee_type={ee_type}, "
        f"duration={duration_s}, camera_list={camera_config['camera_list']}"
    )


__all__ = [
    "Status",
    "update_process_result",
    "calculate_folder_size",
    "create_meta_info",
]
