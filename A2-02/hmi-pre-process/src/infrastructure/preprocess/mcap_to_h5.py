from __future__ import annotations

import itertools
import os
from pathlib import Path

import h5py
import numpy as np
from loguru import logger
from mcap.reader import make_reader

from core.config import settings
from core.error_codes import Errors
from core.exceptions import AppError
from infrastructure.mcap.mapping import load_mcap_mapping
from infrastructure.mcap.ros2_deserializer import Ros2CdrDeserializer
from shared.robot_info import get_machine_info

from .paths import JOINT_NAMES_PATH


def _load_joint_names() -> dict:
    """
    从 joint_name.json 加载关节名。
    结构需与 mcap_mapping.yaml 一致：robot 按 machineType，gripper 按 eeType 独立配置。
    """
    data = __import__("json").loads(Path(JOINT_NAMES_PATH).read_text(encoding="utf-8"))
    info = get_machine_info()
    mt = info.get("machineType")
    ee = info.get("endEffectorType")

    robot_map = data.get("robot") or {}
    gripper_map = data.get("gripper") or {}

    if not mt:
        raise KeyError("machineType 为空，无法加载 joint_name.json.robot")
    if not ee:
        raise KeyError("endEffectorType 为空，无法加载 joint_name.json.gripper")

    robot = robot_map.get(mt)
    if robot is None:
        raise KeyError(f"joint_name.json 的 robot 未包含机器类型: {mt!r}")

    gripper = gripper_map.get(ee)
    if gripper is None:
        raise KeyError(f"joint_name.json 的 gripper 未包含末端类型: {ee!r}")

    return {"robot": robot, "gripper": gripper}


def create_raw_joints_h5(record_path: str, *, with_gripper: bool) -> str:
    os.makedirs(os.path.join(record_path, "record"), exist_ok=True)
    file_path = os.path.join(record_path, "record", "raw_joints.h5")
    with h5py.File(file_path, "w") as f:
        action = f.create_group("action")
        state = f.create_group("state")
        action.create_group("robot")
        state.create_group("robot")
        if with_gripper:
            action.create_group("gripper")
            state.create_group("gripper")
    return file_path


def _write_state(
    h5_path: str,
    mcap_file: str,
    des: Ros2CdrDeserializer,
    *,
    group: str,
    names: list,
    topic: str,
    type_str: str,
    is_v2: bool,
) -> None:
    if not os.path.exists(mcap_file) or os.path.getsize(mcap_file) == 0:
        return
    efforts = []
    positions = []
    velocities = []
    temperatures = []
    timestamps = []
    num = len(names)

    with open(mcap_file, "rb") as f:
        reader = make_reader(f)
        for _, channel, msg in reader.iter_messages():
            if channel.topic != topic:
                continue
            m = des.deserialize(msg.data, type_str)
            header = m.header
            stamp_ns = header.stamp.sec * 1_000_000_000 + header.stamp.nanosec
            timestamps.append(stamp_ns)

            if is_v2:
                names_msg = m.name
                pos = m.position
                vel = m.velocity
                eff = m.effort
                tmp = m.temperature
            else:
                names_msg = m.joint_names
                pos = m.positions
                vel = m.velocities
                eff = m.efforts
                tmp = m.temperatures

            e_row = [np.nan] * num
            p_row = [np.nan] * num
            v_row = [np.nan] * num
            t_row = [np.nan] * num
            for n, p, v, e, t in itertools.zip_longest(
                names_msg, pos, vel, eff, tmp, fillvalue=np.nan
            ):
                if n in names:
                    idx = names.index(n)
                    p_row[idx] = p
                    v_row[idx] = v
                    e_row[idx] = e
                    t_row[idx] = t

            efforts.append(e_row)
            positions.append(p_row)
            velocities.append(v_row)
            temperatures.append(t_row)

    with h5py.File(h5_path, "a") as h5:
        grp = h5.require_group(f"state/{group}")
        grp.create_dataset("efforts", data=np.array(efforts, dtype=float))
        grp.create_dataset("positions", data=np.array(positions, dtype=float))
        grp.create_dataset("velocities", data=np.array(velocities, dtype=float))
        grp.create_dataset("temperatures", data=np.array(temperatures, dtype=float))
        grp.create_dataset("timestamp", data=np.array(timestamps, dtype=np.int64))


def _write_command(
    h5_path: str,
    mcap_file: str,
    des: Ros2CdrDeserializer,
    *,
    group: str,
    names: list,
    topic: str,
    type_str: str,
    is_v2: bool,
) -> None:
    if not os.path.exists(mcap_file) or os.path.getsize(mcap_file) == 0:
        return

    num = len(names)
    timestamps = []
    positions = []
    velocities = []
    efforts = []
    accelerations = []
    decelerations = []
    torque_rates = []
    param1 = []
    param2 = []
    param3 = []

    with open(mcap_file, "rb") as f:
        reader = make_reader(f)
        for _, channel, msg in reader.iter_messages():
            if channel.topic != topic:
                continue
            m = des.deserialize(msg.data, type_str)
            header = m.header
            stamp_ns = header.stamp.sec * 1_000_000_000 + header.stamp.nanosec
            timestamps.append(stamp_ns)

            if is_v2:
                names_msg = m.name
                pos = m.position
                vel = m.velocity
                eff = m.effort
                p1 = m.param1
                p2 = m.param2
                p3 = m.param3
            else:
                names_msg = m.joint_names
                pos = m.positions
                vel = m.velocities
                eff = m.efforts
                acc = m.accelerations
                dec = m.decelerations
                tor = m.torque_rates

            p_row = [np.nan] * num
            v_row = [np.nan] * num
            e_row = [np.nan] * num

            if is_v2:
                p1_row = [np.nan] * num
                p2_row = [np.nan] * num
                p3_row = [np.nan] * num
                for n, p, v, e, a, b, c in itertools.zip_longest(
                    names_msg, pos, vel, eff, p1, p2, p3, fillvalue=np.nan
                ):
                    if n in names:
                        idx = names.index(n)
                        p_row[idx] = p
                        v_row[idx] = v
                        e_row[idx] = e
                        p1_row[idx] = a
                        p2_row[idx] = b
                        p3_row[idx] = c
                param1.append(p1_row)
                param2.append(p2_row)
                param3.append(p3_row)
            else:
                acc_row = [np.nan] * num
                dec_row = [np.nan] * num
                tor_row = [np.nan] * num
                for n, p, v, e, a, b, c in itertools.zip_longest(
                    names_msg, pos, vel, eff, acc, dec, tor, fillvalue=np.nan
                ):
                    if n in names:
                        idx = names.index(n)
                        p_row[idx] = p
                        v_row[idx] = v
                        e_row[idx] = e
                        acc_row[idx] = a
                        dec_row[idx] = b
                        tor_row[idx] = c
                accelerations.append(acc_row)
                decelerations.append(dec_row)
                torque_rates.append(tor_row)

            positions.append(p_row)
            velocities.append(v_row)
            efforts.append(e_row)

    with h5py.File(h5_path, "a") as h5:
        grp = h5.require_group(f"action/{group}")
        grp.create_dataset("positions", data=np.array(positions, dtype=float))
        grp.create_dataset("velocities", data=np.array(velocities, dtype=float))
        grp.create_dataset("efforts", data=np.array(efforts, dtype=float))
        grp.create_dataset("timestamp", data=np.array(timestamps, dtype=np.int64))

        if is_v2:
            grp.create_dataset("param1", data=np.array(param1, dtype=np.float64))
            grp.create_dataset("param2", data=np.array(param2, dtype=np.float64))
            grp.create_dataset("param3", data=np.array(param3, dtype=np.float64))
        else:
            grp.create_dataset(
                "accelerations", data=np.array(accelerations, dtype=float)
            )
            grp.create_dataset(
                "decelerations", data=np.array(decelerations, dtype=float)
            )
            grp.create_dataset(
                "torque_rates", data=np.array(torque_rates, dtype=np.float64)
            )


def write_mcap_to_h5(record_path: str) -> None:
    """
    统一的 MCAP -> HDF5 生成（支持 robot + gripper）。
    - topic/type 通过 config/mcap_mapping.yaml 决定
    - 反序列化仅使用 ROS2 环境类型
    """
    try:
        info = get_machine_info()
        machine_type = info.get("machineType")
        ee_type = info.get("endEffectorType")

        mapping = load_mcap_mapping(
            mapping_file=settings.MCAP_MAPPING_FILE,
            machine_type=machine_type,
            ee_type=ee_type,
        )

        des = Ros2CdrDeserializer()
        names = _load_joint_names()

        with_gripper = bool(settings.MCAP_ENABLE_GRIPPER and names["gripper"])
        h5_path = create_raw_joints_h5(record_path, with_gripper=with_gripper)
        logger.info(
            "开始 MCAP->HDF5 转换 "
            f"record_path={record_path}, h5_path={h5_path}, "
            f"machine_type={machine_type}, ee_type={ee_type}, "
            f"mapping_file={settings.MCAP_MAPPING_FILE}, with_gripper={with_gripper}"
        )

        # robot state/command
        _write_state(
            h5_path,
            os.path.join(record_path, "record", "joint-states", "joint-states_0.mcap"),
            des,
            group="robot",
            names=names["robot"],
            topic=mapping.joint_states.topic,
            type_str=mapping.joint_states.type,
            is_v2=False,
        )
        _write_command(
            h5_path,
            os.path.join(
                record_path, "record", "joint-commands", "joint-commands_0.mcap"
            ),
            des,
            group="robot",
            names=names["robot"],
            topic=mapping.joint_commands.topic,
            type_str=mapping.joint_commands.type,
            is_v2=False,
        )

        if with_gripper:
            _write_state(
                h5_path,
                os.path.join(
                    record_path, "record", "gripper-states", "gripper-states_0.mcap"
                ),
                des,
                group="gripper",
                names=names["gripper"],
                topic=mapping.gripper_states.topic,
                type_str=mapping.gripper_states.type,
                is_v2=True,
            )
            _write_command(
                h5_path,
                os.path.join(
                    record_path, "record", "gripper-commands", "gripper-commands_0.mcap"
                ),
                des,
                group="gripper",
                names=names["gripper"],
                topic=mapping.gripper_commands.topic,
                type_str=mapping.gripper_commands.type,
                is_v2=True,
            )
        logger.info(
            "MCAP->HDF5 转换完成 "
            f"record_path={record_path}, h5_path={h5_path}, with_gripper={with_gripper}"
        )
    except AppError:
        # 下层已经包装为业务错误，直接抛给上层。
        raise
    except Exception as e:
        # 统一将 MCAP 相关异常包装为 MCAP 解析失败，避免将底层细节直接暴露给 Agent。
        logger.exception(f"MCAP->HDF5 转换过程中发生异常: {e}")
        raise AppError(Errors.MCAP_PARSE_FAILED, detail=str(e))


__all__ = ["write_mcap_to_h5"]
