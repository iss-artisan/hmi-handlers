from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import yaml


@dataclass(frozen=True)
class TopicType:
    topic: str
    type: str


@dataclass(frozen=True)
class McapMapping:
    joint_states: TopicType
    joint_commands: TopicType
    gripper_states: TopicType
    gripper_commands: TopicType


def _get(d: Dict[str, Any], path: Tuple[str, ...]) -> Any:
    cur: Any = d
    for p in path:
        cur = cur[p]
    return cur


def load_mcap_mapping(
    *,
    mapping_file: str,
    machine_type: Optional[str],
    ee_type: Optional[str],
) -> McapMapping:
    """
    根据 machineType + eeType 加载 topic/type 映射。
    配置结构（与 joint_name.json 一致）：
    - robot: 按 machineType 精确匹配（不支持 default 回退）
    - gripper: 按 eeType 精确匹配（不支持 default 回退）
    """
    root = Path(mapping_file)
    data = yaml.safe_load(root.read_text(encoding="utf-8")) or {}

    robot_map = data.get("robot") or {}
    gripper_map = data.get("gripper") or {}

    if not machine_type:
        raise KeyError("machine_type 为空，无法加载 mcap_mapping.robot")
    if not ee_type:
        raise KeyError("ee_type 为空，无法加载 mcap_mapping.gripper")

    joint = robot_map.get(machine_type)
    if joint is None:
        raise KeyError(f"mcap_mapping 的 robot 未包含机器类型: {machine_type!r}")

    gripper = gripper_map.get(ee_type)
    if gripper is None:
        raise KeyError(f"mcap_mapping 的 gripper 未包含末端类型: {ee_type!r}")

    return McapMapping(
        joint_states=TopicType(
            topic=_get(joint, ("states", "topic")),
            type=_get(joint, ("states", "type")),
        ),
        joint_commands=TopicType(
            topic=_get(joint, ("commands", "topic")),
            type=_get(joint, ("commands", "type")),
        ),
        gripper_states=TopicType(
            topic=_get(gripper, ("states", "topic")),
            type=_get(gripper, ("states", "type")),
        ),
        gripper_commands=TopicType(
            topic=_get(gripper, ("commands", "topic")),
            type=_get(gripper, ("commands", "type")),
        ),
    )
