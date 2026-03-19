from postprocess.utils.log_util import Log

logger = Log.get_logger(__name__)

def find_closest_indices(base_array, target_data):
    '''允许索引重复 补帧'''
    # 输入校验
    if not isinstance(base_array, (list, np.ndarray)):
        raise ValueError("base_array 必须是列表或 NumPy 数组")

    result_indices = []
    # 将 base_array 转换为 NumPy 数组以统一处理
    base_array = np.array(base_array)
    target_data = np.array(target_data)

    # 提前计算差值矩阵，减少重复计算
    differences = np.abs(target_data[np.newaxis, :] - base_array[:, np.newaxis])
    closest_indices = np.argmin(differences, axis=1)

    # 转换为 Python 原生整数并返回
    return [int(index) for index in closest_indices]


def find_closest_indices_and_differences(base_array, target_data):
    '''允许索引重复 补帧，并返回最接近的索引和差异'''
    # 输入校验
    if not isinstance(base_array, (list, np.ndarray)):
        raise ValueError("base_array 必须是列表或 NumPy 数组")

    # 将 base_array 转换为 NumPy 数组以统一处理
    base_array = np.array(base_array)
    target_data = np.array(target_data)

    # 提前计算差值矩阵，减少重复计算
    try:
        differences = np.abs(target_data[np.newaxis, :] - base_array[:, np.newaxis])
        closest_indices = np.argmin(differences, axis=1)
        closest_differences = differences[np.arange(len(base_array)), closest_indices]

        # 转换为 Python 原生整数和浮点数并返回
        return [int(index) for index in closest_indices], [int(diff) for diff in closest_differences]
    except Exception as e:
        logger.error(f"发生错误: {e}")
        raise e


import numpy as np
from typing import Tuple


def match_timestamps(target_timestamp: np.ndarray, source_timestamp: np.ndarray,
                     threshold_ns: float = 0, max_threshold_ns: float = None, max_count: int = None) -> Tuple[np.ndarray, np.ndarray, bool]:

    # 处理空数组情况
    if len(target_timestamp) == 0 or len(source_timestamp) == 0:
        return np.array([], dtype=np.int64), np.array([], dtype=np.int64), True

    # 排序 target_timestamp 以支持二分查找
    sorted_target_indices = np.argsort(target_timestamp)
    sorted_target_timestamp = target_timestamp[sorted_target_indices]

    matched_source_indices = []
    matched_target_indices = []
    target_used = np.zeros(len(target_timestamp), dtype=bool)
    out_of_bounds_count = 0

    for i, source_time in enumerate(source_timestamp):
        # 使用二分查找找到最接近的 target_time
        idx = np.searchsorted(sorted_target_timestamp, source_time)
        closest_target_index = -1
        closest_time_diff = float('inf')

        # 检查右侧最近的 target_time
        if idx < len(sorted_target_timestamp):
            time_diff = abs(sorted_target_timestamp[idx] - source_time)
            if time_diff < closest_time_diff:
                closest_time_diff = time_diff
                closest_target_index = sorted_target_indices[idx]

        # 检查左侧最近的 target_time
        if idx > 0:
            time_diff = abs(sorted_target_timestamp[idx - 1] - source_time)
            if time_diff < closest_time_diff:
                closest_time_diff = time_diff
                closest_target_index = sorted_target_indices[idx - 1]

        # 判断是否匹配
        if closest_target_index != -1:
            if closest_time_diff < threshold_ns and not target_used[closest_target_index]:
                matched_source_indices.append(i)
                matched_target_indices.append(closest_target_index)
                target_used[closest_target_index] = True
            elif max_threshold_ns is not None and closest_time_diff <= max_threshold_ns:
                pass  # 在最大阈值范围内，但不计入匹配
            else:
                out_of_bounds_count += 1
                logger.warning(f"次数:{out_of_bounds_count} index:{i} closest_time_diff:{closest_time_diff} "
                               f"target_ns:{source_time} source_ns:{source_time}")
                if max_count is not None and out_of_bounds_count > max_count:
                    logger.error(
                        f"次数超过{max_count}次:{out_of_bounds_count} index:{i} closest_target_index:{closest_target_index}")
                    return (np.array(matched_source_indices, dtype=np.int64),
                            np.array(matched_target_indices, dtype=np.int64), False)
        elif max_threshold_ns is not None and closest_time_diff >= max_threshold_ns:
            logger.error(
                f"最小差值大于最大阈值:{closest_time_diff} index:{i} closest_target_index:{closest_target_index}")
            return (np.array(matched_source_indices, dtype=np.int64),
                    np.array(matched_target_indices, dtype=np.int64), False)

    # 判断数据是否合格
    is_data_qualified = out_of_bounds_count <= (max_count if max_count is not None else float('inf'))
    return (np.array(matched_source_indices, dtype=np.int64),
            np.array(matched_target_indices, dtype=np.int64), is_data_qualified)

def combine_arrays(a, b):
    """
    将两个数组 a 和 b 按照对应位置的元素相加，返回一个新的数组。
    如果两个数组长度不同，则只处理较短数组的长度部分。

    参数:
        a (list): 第一个数组
        b (list): 第二个数组

    返回:
        list: 结果数组
    """
    # 类型检查，确保输入为列表
    if not isinstance(a, list) or not isinstance(b, list):
        raise TypeError("输入必须是两个列表")

    try:
        # 使用 zip 同时遍历两个数组，避免显式索引操作
        combined = [x + y for x, y in zip(a, b)]
    except TypeError as e:
        # 捕获类型错误并抛出更明确的异常信息
        raise ValueError("数组中的元素无法相加，请确保元素类型支持加法") from e

    return combined


def filter_values_by_diffs( new_value, diffs, threshold):
    if len(new_value) != len(diffs):
        logger.error(f"Mismatch between new_value and diffs lengths: {len(new_value)} != {len(diffs)}")
        return new_value

    filtered_value = []
    for val, diff in zip(new_value, diffs):
        if diff > threshold:
            # 若 val 是列表，生成等长的 None 列表；否则直接填充 None
            if isinstance(val, list):
                filtered_value.append([None] * len(val))
            else:
                filtered_value.append(None)
        else:
            filtered_value.append(val)

    return filtered_value