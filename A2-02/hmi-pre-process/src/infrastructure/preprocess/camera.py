from __future__ import annotations

import json
import os
from decimal import Decimal
from pathlib import Path
from typing import Dict

from loguru import logger

from .paths import CAMERA_JSON_FILE
from shared.robot_info import get_machine_type


def _analyze_image_fps(start_time: Decimal, end_time: Decimal, image_path: str) -> str:
    image_files = Path(image_path).glob("*.jpg")
    ts = []
    for f in image_files:
        try:
            ts.append(float(f.stem))
        except Exception:
            continue
    image_count = sum(1 for t in ts if float(start_time) <= t <= float(end_time))
    if image_count <= 0:
        return "0"
    time_range = float(end_time - start_time)
    if time_range <= 0:
        return "0"
    return f"{(image_count / time_range):.7f}"


def create_camera(start_time: Decimal, end_time: Decimal, record_path: str) -> None:
    """
    创建 camera 目录及 fps 信息。
    """
    config_data = json.loads(Path(CAMERA_JSON_FILE).read_text(encoding="utf-8"))
    machine_type = get_machine_type()
    cams = config_data.get(machine_type) or {}
    fps: Dict[str, str] = {}
    for camera_name in cams.keys():
        camera_path = os.path.join(record_path, "camera", camera_name, "color")
        fps[camera_name] = _analyze_image_fps(start_time, end_time, camera_path)

    meta_path = Path(record_path) / "meta_info.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta.setdefault("fps", {}).update(fps)
    meta_path.write_text(
        json.dumps(meta, indent=4, ensure_ascii=False), encoding="utf-8"
    )
    logger.info(
        f"计算 camera fps 完成 record_path={record_path}, "
        f"camera_config_path={CAMERA_JSON_FILE}, machine_type={machine_type}, fps={fps}"
    )


def check_fps(record_path: str, minimum_frame_rate: float = 29.5) -> bool:
    """检查 fps 是否满足最小帧率要求，并写回 meta_info.json。"""
    meta_path = Path(record_path) / "meta_info.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    camera_list = meta.get("camera_list", [])
    fps_dict = meta.get("fps", {})

    ok = True
    for cam in camera_list:
        fps = fps_dict.get(cam)
        if fps is None:
            ok = False
            break
        try:
            v = float(str(fps).replace(",", "").replace(" ", ""))
        except Exception:
            ok = False
            break
        if v < minimum_frame_rate:
            ok = False
            break

    meta.setdefault("fps", {}).update({"integrity": ok})
    meta_path.write_text(json.dumps(meta, indent=4), encoding="utf-8")
    logger.info(
        f"fps 检查完成 record_path={record_path}, camera_list={camera_list}, ok={ok}"
    )
    return ok


__all__ = ["create_camera", "check_fps"]
