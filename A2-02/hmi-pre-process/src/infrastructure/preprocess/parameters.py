from __future__ import annotations

import json
from pathlib import Path

from loguru import logger

from shared.robot_info import get_machine_type

from .paths import JOINT_MAPPING_PATH


def create_parameters(record_path: str) -> None:
    """创建 parameters 目录及关节映射文件。"""
    parameters_dir = Path(record_path) / "parameters"
    parameters_dir.mkdir(parents=True, exist_ok=True)

    meshes_dir = parameters_dir / "meshes"
    meshes_dir.mkdir(parents=True, exist_ok=True)
    machine_type = get_machine_type()
    mapping = json.loads(Path(JOINT_MAPPING_PATH).read_text(encoding="utf-8"))
    (meshes_dir / "joint_map.json").write_text(
        json.dumps(mapping.get(machine_type, {})), encoding="utf-8"
    )
    logger.info(
        f"创建parameters成功 record_path={record_path}, meshes_dir={meshes_dir}, "
        f"machine_type={machine_type}, joint_mapping_path={JOINT_MAPPING_PATH}"
    )


__all__ = ["create_parameters"]
