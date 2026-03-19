import glob
import json
import os
import shutil
from pathlib import Path

from postprocess.utils.log_util import Log

logger = Log.get_logger(__name__)
# clear the local data directory

def clear_local_data(path):
    if os.path.exists(path):
        shutil.rmtree(path)
    os.makedirs(path)

def copy_data_directory(source_path, destination_path, excluding_dir):
    # copy the directory excluding the 'excluding_dir' directory
    # 定义忽略函数
    def ignore_excluding_dir(directory, files):
        return [f for f in files if os.path.join(directory, f) == os.path.join(source_path, excluding_dir)]

    # 使用 shutil.copytree 并传入 ignore 函数
    shutil.copytree(source_path, destination_path, ignore=ignore_excluding_dir)

def mk_dir(path):
    if not os.path.exists(path):
        os.makedirs(path)


async def parsing_meta_info(meta_info_path):
    try:
        meta_info_path = Path(meta_info_path)
        with meta_info_path.open('r', encoding='utf-8') as file:
            meta_info = json.load(file)
        return meta_info
    except FileNotFoundError:
        logger.error(f"File not found: {meta_info_path}")
        raise
    except json.JSONDecodeError:
        logger.error(f"Error decoding JSON from file: {meta_info_path}")
        raise
    except Exception as e:
        logger.error(f"Unexpected error while parsing meta info: {e}")
        raise

def format_image_to_nanoseconds(directory):
    try:
        # 确保目录存在并可访问
        if not os.path.isdir(directory):
            raise ValueError(f"指定的目录不存在: {directory}")

        # 使用单次遍历获取所有.png和.jpg文件
        all_files = [
            file for file in glob.glob(os.path.join(directory, '**', '*'), recursive=True)
            if file.lower().endswith(('.png', '.jpg'))
        ]

        return all_files

    except (OSError, ValueError) as e:
        # 捕获并处理可能的异常
        print(f"发生错误: {e}")
        return []


def convert_to_nanoseconds(ts):

    # 将 ts 转换为字符串并移除可能的负号
    ts_str = str(abs(ts)) if isinstance(ts, (int, float)) else ts.strip()

    # 分离整数部分和小数部分
    if '.' in ts_str:
        integer_part, decimal_part = ts_str.split('.', 1)
        result_str = integer_part + decimal_part
    else:
        result_str = ts_str

    # 截断或填充结果字符串到 19 位
    if len(result_str) > 19:
        result_str = result_str[:19]
    elif len(result_str) < 19:
        result_str = result_str.ljust(19, '0')

    # 返回整数形式的结果
    return int(result_str)

async def file_exists(file):
    return os.path.exists(file)


async def remove_file(file):
    """
    异步删除文件
    :param file: 文件路径
    """
    try:
        # 检查文件是否存在
        exists = await file_exists(file)
        if exists:
            await asyncio.to_thread(os.remove, file)
        else:
            print(f"Warning: File '{file}' does not exist.")
    except (OSError, PermissionError) as e:
        print(f"Error while removing file '{file}': {e}")

async def copy_file(src, des):
    """
    异步复制文件
    :param src: 源文件路径
    :param des: 目标文件路径
    """
    source_path = Path(src)

    try:
        # 验证源路径是否存在
        if not source_path.exists():
            print(f"Error: Source file '{src}' does not exist.")
            return

        # 检查目标路径是否存在
        destination_exists = await file_exists(des)
        if not destination_exists:
            await asyncio.to_thread(shutil.copy, src, des)
        else:
            print(f"Warning: Destination file '{des}' already exists.")
    except (OSError, PermissionError, shutil.SameFileError) as e:
        print(f"Error while copying file from '{src}' to '{des}': {e}")


import asyncio
import h5py


async def read_h5(input_file):
    '''
    异步读取 HDF5 文件。

    参数:
        input_file (str): HDF5 文件路径。

    返回:
        h5py.File: 打开的 HDF5 文件对象。
    '''
    loop = asyncio.get_event_loop()

    # 使用 run_in_executor 将同步阻塞操作放入线程池中执行
    try:
        file_obj = await loop.run_in_executor(None, h5py.File, input_file, 'r')
        return file_obj
    except FileNotFoundError:
        raise ValueError(f"文件 '{input_file}' 不存在，请检查路径是否正确。")
    except PermissionError:
        raise ValueError(f"无权限访问文件 '{input_file}'，请检查文件权限。")
    except Exception as e:
        raise RuntimeError(f"读取文件时发生未知错误: {e}")

def write_json(file_path, data):
    with open(file_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

def read_json(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    return data