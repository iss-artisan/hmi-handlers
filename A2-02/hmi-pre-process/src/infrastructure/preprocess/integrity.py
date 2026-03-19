from __future__ import annotations

import json
import os
from pathlib import Path

from loguru import logger

from shared.robot_info import get_machine_info

from .paths import FILE_INTEGRITY_TEMPLATE


def _is_file(name: str) -> bool:
    return "." in name and not name.startswith(".") and not name.endswith(".")


def _update_integrity(record_path: str, meta: dict, ok: bool, reason: str) -> None:
    meta["integrity"]["integrity"] = ok
    meta["integrity"]["reason"] = reason
    (Path(record_path) / "meta_info.json").write_text(
        json.dumps(meta, indent=4), encoding="utf-8"
    )


def _validate_structure(
    check_directory: str, template: dict, record_path: str, meta_info: dict
) -> bool:
    for name, sub in template.items():
        current = os.path.join(check_directory, name)
        if _is_file(name):
            if not os.path.exists(current):
                _update_integrity(record_path, meta_info, False, f"{current} not found")
                return False
        else:
            if not os.path.isdir(current):
                _update_integrity(
                    record_path, meta_info, False, f"{current} is not a directory"
                )
                return False
            if not isinstance(sub, dict):
                _update_integrity(
                    record_path, meta_info, False, f"{name} is not a directory"
                )
                return False
            if not _validate_structure(current, sub, record_path, meta_info):
                return False
    _update_integrity(record_path, meta_info, True, "")
    return True


def check_file_integrity(record_path: str) -> None:
    """根据模板检查文件/目录结构是否完整，并更新 meta_info.json.integrity。"""
    template_all = json.loads(Path(FILE_INTEGRITY_TEMPLATE).read_text(encoding="utf-8"))
    info = get_machine_info()
    machine_type = info.get("machineType")
    ee_type = info.get("endEffectorType")

    template_node = template_all.get(machine_type) or {}
    if isinstance(template_node, dict) and (
        "default" in template_node or "ee_type" in template_node
    ):
        ee_map = template_node.get("ee_type") or {}
        template = ee_map.get(ee_type) or template_node.get("default") or {}
    else:
        template = template_node

    meta_path = Path(record_path) / "meta_info.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    ok = _validate_structure(record_path, template, record_path, meta)
    logger.info(
        "文件完整性检查完成 "
        f"record_path={record_path}, machine_type={machine_type}, ee_type={ee_type}, ok={ok}"
    )


__all__ = ["check_file_integrity"]
