import asyncio
import math
from enum import Enum

import h5py
import numpy as np

from postprocess.utils import file_util
from postprocess.utils.config import single_interval
from postprocess.utils.file_util import  write_json
from postprocess.utils.list import find_closest_indices, find_closest_indices_and_differences, filter_values_by_diffs
from postprocess.utils.log_util import Log
from postprocess.utils.variables import view_config_variable

logger = Log.get_logger(__name__)


class DataStructure:

    def __init__(self, type_name, name, value, attrs=None, child=None):
        # 输入验证
        self.type = type_name
        self.name = name
        self.value = value
        self.attrs = attrs if attrs is not None else []
        self.child = child if child is not None else None

    def to_dict(self):
        # 转换为字典
        result = {
            'type': self.type,
            'name': self.name,
            'value': self.value,
            'attrs': self.attrs,
            'child': self.child
        }

        # 检查 child 是否为可迭代对象
        if self.child is not None:
            if not isinstance(self.child, (list, tuple)):
                raise TypeError("Child must be a list or tuple of DataStructure objects.")

            # 确保 child 中的每个元素都是 DataStructure 类型
            try:
                result['child'] = [child.to_dict() for child in self.child if isinstance(child, DataStructure)]
            except AttributeError as e:
                raise TypeError("All elements in 'child' must be instances of DataStructure.") from e

        return result


class StateErr(Enum):
    MISSING_DATA = '数据丢失,关节角组帧失败'
    DEFAULT_MSG = ''


class State:

    def __init__(self, meta_info, raw_data_path, output_path = None, review_path = None, idx_tps_map = None):
        self.action_robot_res_index = None
        self.action_gripper_res_index = None
        self.state_robot_unused_keys = None
        self.state_robot_res_index = None
        self.state_gripper_unused_keys = None
        self.state_gripper_res_index = None
        self.low_fps_group = [
            'head',
            'waist']
        self.h5 = None
        self.idx_tps_map = idx_tps_map
        self.base_channel_tps = idx_tps_map
        self.raw_data_path = raw_data_path
        self.h5_path = self.raw_data_path.joinpath('record/raw_joints.h5')
        self.joint_map = self.raw_data_path.joinpath('parameters/meshes/joint_map.json')
        self.review_path = review_path
        self.state_json = self.review_path.joinpath('state.json')
        self.meta_json = self.review_path.joinpath('meta.json')
        self.output_path = output_path
        self.timestamp_key = 'timestamp'
        self.position_key = 'positions'
        self.joint_key = 'joint'
        self.end_key = 'end'
        self.effector_key = 'effector'
        self.real_key = 'state'
        self.action_key = 'action'
        self.part = [
            "robot",
            "gripper"
        ]
        self.required_keys = [
            "efforts",
            "positions",
            "velocities",
            "temperatures",
            "timestamp"
        ]
        self.h5_group_type = 'group'
        self.h5_dataset_type = 'dataset'
        self.h5_attrs_type = 'attrs'
        self.aligned_joint_path = self.output_path.joinpath('aligned_joints.h5')
        self.meta = meta_info
        # self.meta_path = self.output_path.joinpath('meta_info.json')
        self.duration_field = 'duration'
        self.file_size_field = 'file_size'


    def async_write_h5(self, data):
        self.write_h5(data, h5py.File(self.aligned_joint_path, 'w'))

    def write_h5(self, data_structures, h5_group):
        """
        写入 HDF5 数据。
        :param data_structures: 数据结构列表
        :param h5_group: 当前的 HDF5 组
        """
        if not data_structures:
            logger.warning("数据结构为空，无需写入。")
            return

        for item in data_structures:
            group_name = item.name
            try:
                if item.type == self.h5_group_type:
                    if group_name is None:
                        logger.warning(f"组名为空，跳过创建组: {item}")
                        continue

                    group = h5_group.create_group(group_name)
                    if item.attrs:
                        for attr in item.attrs:
                            if 'name' in attr and 'value' in attr:
                                group.attrs[attr['name']] = attr['value']
                            else:
                                logger.warning(f"属性格式不正确: {attr}")
                    if item.child:
                        self.write_h5(item.child, group)
                elif item.type == self.h5_dataset_type:
                    if group_name is None or item.value is None:
                        logger.warning(f"数据集名称或值为空，跳过创建数据集: {item}")
                        continue

                    dataset_value = item.value
                    # h5_group.create_dataset(group_name, data=dataset_value)
                    if group_name != self.timestamp_key and isinstance(dataset_value, list):
                        dataset_value = np.array(dataset_value, dtype=np.float64)  # 或其他适当的类型

                    if group_name != self.timestamp_key and isinstance(dataset_value, np.ndarray):
                        dataset_value = np.where(dataset_value is None, np.nan, dataset_value)

                    h5_group.create_dataset(group_name, data=dataset_value)
                else:
                    logger.warning(f"未知类型的数据项: {item}")
                    raise RuntimeError(f"未知类型的数据项: {item}")
            except ValueError as e:
                logger.error(f"创建组或数据集时发生错误: {e}")
                raise e
            except RuntimeError as e:
                logger.error(f"HDF5 操作运行时错误: {e}")
                raise e
            except Exception as e:
                logger.error(f"未知错误: {e}")
                raise e


    async def check_h5(self):
        try:
            # 检查 h5 文件是否存在
            if not self.h5_path.exists():
                return False, f"h5文件{StateErr.MISSING_DATA.value}"

            # 异步加载 h5 文件
            self.h5 = self.load_h5()

            # 如果 required_keys 为空，直接返回 True
            if not self.required_keys:
                return True, StateErr.DEFAULT_MSG.value

            # 遍历 required_keys，检查每个键是否满足条件
            for key in self.required_keys:
                for part in self.part:
                    if key not in self.h5[self.real_key][part]:
                        return False, f"{key}{StateErr.MISSING_DATA.value}"

            # 如果所有键都满足条件，返回 True
            return True, StateErr.DEFAULT_MSG.value

        except Exception as e:
            # 捕获异常并返回错误信息
            return False, f"检查 h5 文件时发生错误: {str(e)}"

    def load_h5(self,):
        return h5py.File(str(self.h5_path), 'r')

    async def parse_state_h5_and_frame(self, root_group_name):
        if root_group_name is None or root_group_name not in self.h5:
            raise ValueError(f"Invalid root group name: {root_group_name}")

        def process_part(part_name, unused_keys_attr, res_index_attr):
            part_path = f"{root_group_name}/{part_name}"
            if part_name not in self.h5[root_group_name]:
                raise KeyError(f"Missing expected part in HDF5: {part_path}")

            group = self.h5[root_group_name][part_name]
            unused_keys = []

            for k, v in group.items():
                tps = v[:]  # 直接读取数据
                if len(tps) < 1:
                    unused_keys.append(k)

            timestamp_dataset = group.get(self.timestamp_key)
            if timestamp_dataset is None:
                raise KeyError(f"Missing timestamp key '{self.timestamp_key}' in {part_path}")

            k_tps = timestamp_dataset[:].tolist()
            if len(k_tps) < 1:
                raise RuntimeError(f"No valid timestamps found in the state HDF5 file for {part_name}.")

            res_index = find_closest_indices(self.base_channel_tps, k_tps)

            setattr(self, unused_keys_attr, unused_keys)
            setattr(self, res_index_attr, res_index)

        try:
            process_part('robot', 'state_robot_unused_keys', 'state_robot_res_index')
            process_part('gripper', 'state_gripper_unused_keys', 'state_gripper_res_index')
        except KeyError as e:
            raise e
        except Exception as e:
            raise RuntimeError(f"An unexpected error occurred during parsing {root_group_name}: {e}") from e

    # async def parse_action_h5_and_frame(self=None, root_group_name=None):
    #     # 初始化结果字典
    #
    #     try:
    #         # 检查是否存在必要的键
    #         if not hasattr(self, 'h5') or not hasattr(self, 'action_key') or not hasattr(self, 'timestamp_key'):
    #             raise AttributeError("Missing required attributes in 'self' object.")
    #
    #         if root_group_name not in self.h5 or self.action_key not in self.h5:
    #             raise KeyError(f"Invalid root_group_name or action_key: {root_group_name}, {self.action_key}")
    #
    #         for part in self.part:
    #             if part == 'robot':
    #                 tps = self.h5[root_group_name][part][self.timestamp_key][:].tolist()
    #                 if len(tps) < 1 or not np.any(tps):
    #                     self.action_robot_res_index = [[], []]
    #                     return
    #                 # 查找最接近的索引
    #                 closest_indices, diffs = find_closest_indices_and_differences(self.base_channel_tps, tps)
    #                 # 存储结果
    #                 self.action_robot_res_index = [closest_indices, diffs]
    #             elif part == 'gripper':
    #                 tps = self.h5[root_group_name][part][self.timestamp_key][:].tolist()
    #                 if len(tps) < 1 or not np.any(tps):
    #                     self.action_gripper_res_index = [[], []]
    #                     return
    #                 # 查找最接近的索引
    #                 closest_indices, diffs = find_closest_indices_and_differences(self.base_channel_tps, tps)
    #                 # 存储结果
    #                 self.action_gripper_res_index = [closest_indices, diffs]
    #
    #     except AttributeError as ae:
    #         raise AttributeError(f"Attribute error encountered: {ae}")
    #     except KeyError as ke:
    #         raise KeyError(f"Key error encountered: {ke}")
    #     except Exception as e:
    #         raise RuntimeError(f"An unexpected error occurred: {e}")
    async def parse_action_h5_and_frame(self=None, root_group_name=None):
        # 初始化结果字典

        try:
            if root_group_name not in self.h5 or self.action_key not in self.h5:
                raise KeyError(f"Invalid root_group_name or action_key: {root_group_name}, {self.action_key}")

            # 定义部件与结果字段的映射关系
            part_result_map = {
                'robot': 'action_robot_res_index',
                'gripper': 'action_gripper_res_index'
            }

            for part in self.part:
                if part not in part_result_map:
                    continue  # 忽略未知部件

                # 获取时间戳数据
                group = self.h5[root_group_name].get(part, None)
                if group is None:
                    raise KeyError(f"Part '{part}' not found under root_group_name '{root_group_name}'")

                timestamp_dataset = group.get(self.timestamp_key, None)
                if timestamp_dataset is None:
                    raise KeyError(f"Timestamp key '{self.timestamp_key}' not found in part '{part}'")

                tps = timestamp_dataset[:].tolist()

                # 校验时间戳有效性
                if not tps:
                    setattr(self, part_result_map[part], [[], []])
                    continue
                if not np.any(tps):
                    setattr(self, part_result_map[part], [[], []])
                    continue

                # 查找最接近的索引
                closest_indices, diffs = find_closest_indices_and_differences(self.base_channel_tps, tps)

                # 确保返回值符合预期格式
                if not isinstance(closest_indices, (list, np.ndarray)) or not isinstance(diffs, (list, np.ndarray)):
                    raise ValueError(f"Unexpected return type from find_closest_indices_and_differences: "
                                     f"{type(closest_indices)}, {type(diffs)}")

                # 存储结果
                setattr(self, part_result_map[part], [closest_indices, diffs])

        except AttributeError as ae:
            raise AttributeError(f"Attribute error encountered: {ae}")
        except KeyError as ke:
            raise KeyError(f"Key error encountered: {ke}")
        except Exception as e:
            raise RuntimeError(f"An unexpected error occurred: {e}")

    async def get_structure_data(self):
        data_structure = [
            DataStructure(self.h5_dataset_type, 'timestamp', self.base_channel_tps)
        ]

        # 并行执行两个异步任务
        await asyncio.gather(
            self.parse_state_h5_and_frame(self.real_key),
            self.parse_action_h5_and_frame(self.action_key)
        )

        for key in self.h5.keys():
            try:
                item = self.h5[key]
                name = item.name.split('/')[-1]

                # 提取属性，避免使用复杂的 Lambda 表达式
                attrs = [
                    {'name': attr, 'value': item.attrs[attr]}
                    for attr in item.attrs
                ]

                # 简化布尔逻辑
                is_action = key != self.real_key
                parent = []
                # 调用 read_group 方法生成子结构
                for part in self.part:
                    p_item = self.h5[key][part]
                    p_attrs = [
                        {'name': attr, 'value': p_item.attrs[attr]}
                        for attr in p_item.attrs
                    ]
                    child = self.read_group(is_action, p_item, part, p_attrs)
                    parent.append(child)

                # 添加到数据结构中
                data_structure.append(DataStructure(self.h5_group_type, name, None, attrs, parent))
            except KeyError as e:
                # 捕获键不存在的异常，并记录日志
                print(f"KeyError encountered: {e}. Skipping key: {key}")
            except Exception as e:
                # 捕获其他异常，并记录日志
                print(f"Unexpected error encountered: {e}. Skipping key: {key}")

        return data_structure

    def read_group(self, is_action, group, parent_group_name, parent_attrs):
        data_structure = []

        def get_item_name(itm):
            """安全获取 item 的名称"""
            try:
                return itm.name.split('/')[-1] if '/' in itm.name else ""
            except AttributeError:
                return ""

        def get_item_attrs(itm):
            """获取 item 的属性列表"""
            try:
                return [{"name": attr, "value": itm.attrs[attr]} for attr in itm.attrs]
            except Exception as e:
                print(f"Error retrieving attributes for item: {e}")
                return []
        action_res_index = None
        if is_action and parent_group_name == "robot":
            action_res_index = self.action_robot_res_index
        elif  is_action and parent_group_name == "gripper":
            action_res_index = self.action_gripper_res_index

        state_unused_keys = None
        state_res_index = None
        if not is_action and parent_group_name == "robot":
            state_unused_keys = self.state_robot_unused_keys
            state_res_index  = self.state_robot_res_index
        elif not is_action and parent_group_name == "gripper":
            state_unused_keys = self.state_gripper_unused_keys
            state_res_index = self.state_gripper_res_index

        for key in group.keys():
            try:
                item = group[key]
                item_type = self.h5_group_type if isinstance(item, h5py.Group) else self.h5_dataset_type
                name = get_item_name(item)
                attrs = get_item_attrs(item)

                if isinstance(item, h5py.Dataset) and name != self.timestamp_key:
                    value = item[:]
                    if is_action:
                        new_indices = action_res_index[0] if action_res_index else []
                        diffs = action_res_index[1] if action_res_index else []
                        new_value = value[new_indices].tolist() if new_indices else []
                        new_value = filter_values_by_diffs(new_value, diffs, int(single_interval))

                        data_structure.append(DataStructure(
                            item_type, name, new_value, attrs
                        ))
                        continue

                    if name in state_unused_keys:
                        data_structure.append(DataStructure(
                            item_type, name, value, attrs
                        ))
                        continue

                    if name in self.required_keys:
                        new_indices = state_res_index if state_res_index else []
                        new_value = value[new_indices].tolist() if new_indices else []

                        data_structure.append(DataStructure(
                            item_type, name, new_value, attrs
                        ))

            except Exception as e:
                logger.error(f"Error processing item {key}: {e}")
                raise e

        return DataStructure(self.h5_group_type, parent_group_name, None, parent_attrs, data_structure)

    def get_joint_names(self):
        joint_names = []

        # 定义一个函数来从组中提取名称
        def get_names_from_group(grp):
            try:
                # 确保返回的是一个列表，即使只有一个名称
                return [grp['name']] if 'name' in grp else []
            except KeyError:
                # 捕获潜在的 KeyError，并返回空列表
                return []

        # 遍历需要处理的组
        groups = [
            self.h5[self.real_key][self.joint_key].attrs,
            self.h5[self.real_key][self.effector_key].attrs
        ]

        for group in groups:
            try:
                # 获取名称并扩展到 joint_names 列表中
                joint_names.extend(get_names_from_group(group))
            except Exception as e:
                # 捕获其他可能的异常并记录日志
                logger.error(f"Error processing group: {e}")
                raise e

        return joint_names

    async def gen_state_json(self):
        try:
            # 初始化 state_json
            state_json = {
                'view_config': view_config_variable.value,
                'joint_names': file_util.read_json(self.joint_map),
                # 'joint_names': self.get_joint_names()
            }

            # 记录日志，增加上下文信息
            logger.warning(f"gen_state_json - view_config: {view_config_variable.value}")

            # 初始化 joints 和 effectors

            # 读取 aligned_h5 数据，并确保其存在
            aligned_h5_path = self.aligned_joint_path
            if not aligned_h5_path.exists():
                raise ValueError("Aligned H5 file does not exist.")
            # 使用上下文管理器确保文件在使用后被正确关闭
            with h5py.File(str(aligned_h5_path), 'r') as aligned_h5:
                if self.real_key not in aligned_h5:
                    raise ValueError("Aligned H5 data is missing or incomplete")

                # 提前读取所有 required_keys 的数据，减少重复操作
                action_data_0 = aligned_h5[self.real_key][self.part[0]][self.position_key][:].tolist()
                action_data_1 = aligned_h5[self.real_key][self.part[1]][self.position_key][:].tolist()
                action_data = [a + b for a, b in zip(action_data_0, action_data_1)]
                # 遍历action_data将所有NaN值替换为null
                action_data = [[0 if isinstance(x, float) and math.isnan(x) else x for x in sublist] for sublist in action_data]

            # 组合 joints 和 effectors
            state_json['action'] = action_data

            # 将 state_json 写入文件
            write_json(self.state_json, state_json)
        except Exception as e:
            # 捕获异常并记录日志
            logger.error(f"Error in gen_state_json: {e}")
            raise


