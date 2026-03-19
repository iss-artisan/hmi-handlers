import asyncio
import base64
import glob
import heapq
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2

from postprocess.utils.config import base_channel, single_drop_rate, single_interval, after_frame_drop_rate, interval_threshold, \
    frame_threshold, filtered_channels, frame_groups, open_video_frame_number
from postprocess.utils.error import FrameErr
from postprocess.utils.file_util import format_image_to_nanoseconds, convert_to_nanoseconds, file_exists, remove_file, copy_file, \
    write_json
from postprocess.utils.format_util import format_error_message
from postprocess.utils.log_util import Log
from postprocess.utils.variables import idx_tp_variable

logger = Log.get_logger(__name__)


class FrameA202:

    def __init__(self=None, meta_info=None, raw_data_path=None, output_path=None, check_path=None, video_quality=None):
        self.frame_pts_time = {}
        self.after_frame_drop_rate = float(after_frame_drop_rate)
        self.interpolate_image_name = 'interpolate'
        self.interpolate_file_name = output_path.joinpath('camera').joinpath('interpolate.json')
        self.base_channel_interpolate_files = None
        self.interpolate_info = {}
        self.single_drop_rate = float(single_drop_rate)
        self.single_interval = int(single_interval)
        self.clip_start_time_field = 'clip_start_time'
        self.clip_end_time_field = 'clip_end_time'
        self.start_time = None
        self.end_time = None
        self.interval_threshold = int(interval_threshold)
        self.frame_threshold = int(frame_threshold)
        self.meta = meta_info
        self.base_channel = base_channel
        self.base_channel_tps = None
        self.no_need_frame_channels = json.loads(filtered_channels)
        self.single_drop_rate_map = {
            'head_depth': 5}
        # FILTERED_CHANNELS_VARIABLE.value = self.no_need_frame_channels
        self.camera_files = {}
        self.camera_index = {}
        self.cameras = []
        self.fps = self.meta['camera_fps'][0]
        self.raw_data_path = raw_data_path
        self.camera_path = self.raw_data_path.joinpath('camera')
        self.output_path = output_path.joinpath('camera')
        self.check_path = check_path
        self.meta_json = self.check_path.joinpath('meta.json')
        self.image_channels = [
            'color',
            'depth']
        self.all_images = format_image_to_nanoseconds(self.raw_data_path)
        self.open_video_frame = open_video_frame_number
        self.video_quality = video_quality


        self.drop_frame_rate_res = 0
        self.single_drop_frame_rate_res = 0
        self.real_frame_count_res = 0
        self.required_frame_count_res = 0

    async def clip(self):
        # 检查元数据中是否包含必要字段
        if self.clip_start_time_field not in self.meta or self.clip_end_time_field not in self.meta:
            logger.warning("Missing required metadata fields for clipping.")
            return None

        # 转换时间戳并验证有效性
        try:
            self.start_time = convert_to_nanoseconds(self.meta[self.clip_start_time_field])
            self.end_time = convert_to_nanoseconds(self.meta[self.clip_end_time_field])
            if self.start_time is None or self.end_time is None or self.start_time > self.end_time:
                logger.error("Invalid time range detected.")
                return None
        except Exception as e:
            logger.error(f"Error converting time fields: {e}")
            return None

        # 检查 camera_files 是否为空
        if not self.camera_files:
            logger.info("No camera files to process.")
            return None

        # 创建任务列表并执行
        tasks = [self.process_camera_files(camera, tps) for camera, tps in self.camera_files.items()]
        await asyncio.gather(*tasks, return_exceptions=True)

    async def process_camera_files(self, camera, tps):
        """处理单个摄像头的文件"""
        camera_count = 0
        for _, file in tps.items():
            try:
                stem = convert_to_nanoseconds(Path(file).stem)
                if int(stem) < self.start_time or int(stem) > self.end_time:
                    if await file_exists(file):
                        try:
                            await remove_file(file)
                            camera_count += 1
                        except Exception as e:
                            logger.error(f"Failed to remove file {file}: {e}")
            except Exception as e:
                logger.error(f"Error processing file {file}: {e}")

        # 记录处理结果
        logger.warning(f"Camera: {camera} clipped {camera_count} images.")

    async def set_camera_info(self):
        """
        异步设置相机信息，包括文件路径排序、文件加载等。
        """

        # 子函数：按文件名中的数字排序
        def sort_file_paths(file_paths):
            try:
                return sorted(
                    file_paths,
                    key=lambda path: int(Path(path).stem) if Path(path).stem.isdigit() else float('inf')
                )
            except ValueError as e:
                print(f"排序错误: {e}")
                return file_paths

        # 子函数：处理单个相机目录
        async def process_camera(camera):
            camera_dir = self.camera_path / camera
            if not camera_dir.is_dir():
                logger.error(f"警告: 目录 {camera_dir} 不存在")
                return

            for channel in os.listdir(camera_dir):
                if channel not in self.image_channels:
                    continue

                img_dir = camera_dir / channel
                if not img_dir.is_dir():
                    logger.error(f"警告: 目录 {img_dir} 不存在")
                    return

                # 获取所有符合条件的图片文件
                img_files = await asyncio.to_thread(
                    glob.glob, str(img_dir / '**' / '*.jpg'), recursive=True
                )
                if channel == 'depth':
                    img_files += await asyncio.to_thread(
                        glob.glob, str(img_dir / '**' / '*.png'), recursive=True
                    )

                # 排序文件路径
                sorted_color_files = sort_file_paths(img_files)

                # 更新相机信息
                camera_key = f"{camera}_{channel}"
                if camera_key not in self.cameras:
                    self.cameras.append(camera_key)
                self.camera_index[camera_key] = 0
                self.camera_files[camera_key] = {idx: img for idx, img in enumerate(sorted_color_files)}  # 确保为字典

        # 筛选有效的相机目录
        camera_dirs = [
            d for d in os.listdir(self.camera_path)
            if (self.camera_path / d).is_dir()
        ]

        # 并发处理所有相机目录
        tasks = [process_camera(d) for d in camera_dirs]
        await asyncio.gather(*tasks)

    def channal_frame_rate_calculate(self):
        '''丢帧率计算'''
        err_res = []
        drop_frame_info = {}

        try:
            for camera, image in self.camera_files.items():
                if not image:  # 检查是否有图片数据
                    continue

                # 提取时间戳
                tps = [int(convert_to_nanoseconds(Path(img).stem)) for img in image.values()]

                if len(tps) == 0:  # 边界条件：无时间戳
                    drop_frame_info[camera] = {
                        'drop_rate': 0,
                        'required_frame_count': 0,
                        'real_frame_count': 0
                    }
                    continue

                if len(tps) > 1:
                    duration = (max(tps) - min(tps)) / 1000000000
                    required_frame_count = duration * int(frame_groups)
                    real_frame_count = len(tps)
                    error_rate = round(((real_frame_count - required_frame_count) / required_frame_count) * 100, 4)
                else:
                    required_frame_count = len(tps)
                    real_frame_count = len(tps)
                    error_rate = 0

                drop_frame_info[camera] = {
                    'drop_rate': error_rate,
                    'required_frame_count': int(required_frame_count),
                    'real_frame_count': real_frame_count
                }

            # 计算平均值
            self.calculate_average(drop_frame_info)

            for camera, res in drop_frame_info.items():
                if camera in self.single_drop_rate_map.keys():
                    if abs(res['drop_rate']) >= self.single_drop_rate_map[camera]:
                        return (False, format_error_message(
                            FrameErr.HEAD_DEPTH_DROP_RATE_INVALID.value,
                            camera,
                            self.single_drop_rate_map[camera],
                            res['drop_rate']
                        ))

                if abs(res['drop_rate']) >= self.single_drop_rate:
                    err_res.append(f"{camera}:{res['drop_rate']}")

            if err_res:
                return (False, format_error_message(
                    FrameErr.SINGLE_DROP_FRAME_RATE_INVALID.value,
                    ",".join(err_res)
                ))

            # 避免直接修改全局变量
            return True, FrameErr.DEFAULT_MSG.value
        except Exception as e:
            logger.error(f"Error occurred during frame rate check: {str(e)}")
            # 异常处理
            return False, f"Error occurred during frame rate check: {str(e)}"

    def calculate_average(self, drop_frame_info):
        if not drop_frame_info:
            return

        total_drop_rate = 0
        total_required_frame_count = 0
        total_real_frame_count = 0
        count = len(drop_frame_info)

        for res in drop_frame_info.values():
            total_drop_rate += res['drop_rate']
            total_required_frame_count += res['required_frame_count']
            total_real_frame_count += res['real_frame_count']

        self.drop_frame_rate_res = total_drop_rate / count
        self.required_frame_count_res = total_required_frame_count / count
        self.real_frame_count_res = total_real_frame_count / count
        # 提取所有通道的 drop_rate 组成一个 JSON 对象
        drop_rates = {camera: res['drop_rate'] for camera, res in drop_frame_info.items()}
        self.single_drop_frame_rate_res = drop_rates

    def channel_frame_interval_calculate(self):
        '''通道上下帧间隔计算'''
        err_res = set()

        # 边界条件检查
        if not self.camera_files:
            return True, FrameErr.DEFAULT_MSG.value
        if not isinstance(self.single_interval, int) or self.single_interval <= 0:
            raise ValueError("self.single_interval 必须是大于零的整数")

        def extract_timestamps(img_values):
            """从图片路径中提取时间戳"""
            stamps = []
            for img in img_values:
                try:
                    timestamp = int(convert_to_nanoseconds(Path(img).stem))
                    stamps.append(timestamp)
                except Exception as e:
                    logger.error(f"无法解析图片路径 {img} 的时间戳: {e}")
            return sorted(stamps)

        for camera, image in self.camera_files.items():
            if camera in self.no_need_frame_channels:
                continue

            # 提取并排序时间戳
            timestamps = extract_timestamps(image.values())
            if not timestamps:  # 跳过没有有效时间戳的相机
                continue

            # 检查帧间隔
            errors = []
            for i in range(1, len(timestamps)):
                interval = timestamps[i] - timestamps[i - 1]
                if interval > self.single_interval:
                    errors.append((camera, timestamps[i - 1], timestamps[i], interval))

            # 记录错误信息
            if errors:
                err_res.add(camera)
                error_messages = "\n".join(
                    f"{camera}: {prev} 和 {curr} 的间隔为 {interval} ns"
                    for _, prev, curr, interval in errors
                )
                logger.error(error_messages)

        # 返回结果
        if err_res:
            return False, format_error_message(FrameErr.SINGLE_INTERVAL_INVALID.value, ','.join(err_res))
        return True, FrameErr.DEFAULT_MSG.value

    async def base_channel_interpolation_frames(self):
        '''遍历主通道时间戳数组，补帧差值大于34毫秒的帧'''
        # 获取主通道的时间戳列表
        # tps = list(self.camera_files[self.base_channel].values())
        tps = sorted(list(self.camera_files[self.base_channel].values()),key=lambda x: int(convert_to_nanoseconds(Path(x).stem)))

        # 边界条件检查
        if len(tps) < 2:
            # 如果时间戳少于两个，则无需插值
            return

        filled_timestamps = []
        interpolates = []

        try:
            for i in range(len(tps) - 1):
                current_path = Path(tps[i])
                next_path = Path(tps[i + 1])

                # 提取帧号
                current_stem = int(convert_to_nanoseconds(current_path.stem))
                next_stem = int(convert_to_nanoseconds(next_path.stem))
                diff = next_stem - current_stem
                logger.info(f"索引：{i},当前帧号: {current_stem}, 下一帧号: {next_stem}, 间隔: {diff}")
                if diff > self.single_interval:
                    raise ValueError(f"时间戳间隔大于{self.single_interval}毫秒，无法进行插值")

                if self.interval_threshold / 2 < diff < self.interval_threshold:
                    # 插值计算
                    new_frame = (current_stem + next_stem) // 2 / 1000000000
                    new_frame_path = current_path.parent / f"{new_frame}{current_path.suffix}"

                    # 异步复制文件
                    await copy_file(current_path, new_frame_path)

                    # 记录插值结果
                    interpolates.append(str(new_frame))
                    filled_timestamps.append(str(new_frame_path))

                if self.interval_threshold <= diff < self.single_interval:
                    # 插值计算
                    new_frame1 = (current_stem + self.frame_threshold // 2) / 1000000000
                    new_frame_path1 = current_path.parent / f"{new_frame1}{current_path.suffix}"
                    new_frame2 = (current_stem + self.frame_threshold) / 1000000000
                    new_frame_path2 = current_path.parent / f"{new_frame2}{current_path.suffix}"

                    # 异步复制文件
                    await copy_file(current_path, new_frame_path1)
                    await copy_file(next_path, new_frame_path2)

                    # 记录插值结果
                    interpolates.append(str(new_frame1))
                    filled_timestamps.append(str(new_frame_path1))
                    interpolates.append(str(new_frame2))
                    filled_timestamps.append(str(new_frame_path2))

            # 合并原始时间戳与插值时间戳，并按帧号排序
            all_timestamps = sorted(tps + filled_timestamps, key=lambda x: int(convert_to_nanoseconds(Path(x).stem)))
            # 构建新的有序字典
            new_camera_file = {idx: str(f) for idx, f in enumerate(all_timestamps)}
            # 打印新的有序字典
            logger.info(f"新的有序字典: {new_camera_file}")

            # 更新成员变量
            self.base_channel_interpolate_files = interpolates
            self.camera_files[self.base_channel] = new_camera_file

        except Exception as e:
            # 捕获异常并记录日志（可根据需求调整）
            print(f"Error during interpolation: {e}")

    async def frame(self):
        base_channel_images = list(self.camera_files[self.base_channel].values())


        async def single_frame(channel=None, files=None):
            res = []
            usd_idx = set()
            interpolate_idx = 0
            suffix = Path(files[0]).suffix if files else None
            parent = Path(files[0]).parent if files else None

            try:
                # 修复 file_index_map 的定义
                file_index_map = {value: idx for idx, value in enumerate(map(lambda f: int(convert_to_nanoseconds(Path(f).stem)), files))}

                for idx, image in enumerate(base_channel_images):
                    target_value = int(convert_to_nanoseconds(Path(image).stem))
                    channel_idx = []
                    differences = []

                    # 找到符合条件的文件索引
                    for value, file_idx in file_index_map.items():
                        diff = abs(target_value - value)
                        if diff < self.frame_threshold:
                            heapq.heappush(differences, (diff, file_idx))

                    if not differences:
                        res.append(None)
                        continue

                    # 选择最小差异的文件
                    min_diff, min_idx = heapq.heappop(differences)
                    channel_idx.append(min_idx)

                    if differences:
                        _, file_idx = heapq.heappop(differences)
                        channel_idx.append(file_idx)

                    # 确保文件唯一性
                    flag = False
                    for item in channel_idx:
                        if item not in usd_idx:
                            res.append(files[item])
                            usd_idx.add(item)
                            flag = True
                            break

                    if not flag:
                        # 插值生成新文件
                        new_file = parent.joinpath(f"{self.interpolate_image_name}-{interpolate_idx}{suffix}")
                        await copy_file(files[channel_idx[0]], new_file)
                        res.append(str(new_file))
                        interpolate_idx += 1

                # 补充剩余的 None
                res.extend([None] * (len(base_channel_images) - len(res)))
                return {channel: res}

            except Exception as e:
                # 异常处理
                print(f"Error processing channel {channel}: {e}")
                return {channel: [None] * len(base_channel_images)}

        tasks = []
        for channel, files in self.camera_files.items():
            if channel != self.base_channel:
                tasks.append(single_frame(channel, list(files.values())))

        # 并发执行任务
        results = await asyncio.gather(*tasks)
        # 添加 base_channel_images 到 results
        results.append({self.base_channel: base_channel_images})
        return {k: v for d in results for k, v in d.items()}

    async def write_img(self, frames=None, is_filter_channel=None):
        if not frames or not self.cameras:
            return False, FrameErr.DropFrameTooHigh

        tasks = []
        res = []
        base_channel_tps = []
        drop_ids = []

        images_length = len(frames.get(self.base_channel, []))
        for idx in range(images_length):
            item = []
            for channel in self.cameras:
                channel_file = frames.get(channel, [])[idx] if idx < len(frames.get(channel, [])) else None
                if channel_file:
                    item.append({channel: channel_file})
                    continue
                if is_filter_channel and channel not in self.no_need_frame_channels:
                    item = []
                    break
                elif not is_filter_channel:
                    item = []
                    drop_ids.append(idx)
                    break
            if item:
                base_channel_tps.append(int(convert_to_nanoseconds(Path(frames[self.base_channel][idx]).stem)))
                res.append(item)

        if not res:
            return False, FrameErr.DropFrameTooHigh

        duration = (max(base_channel_tps) - min(base_channel_tps)) / 1000000000
        required_frame_count = duration * int(frame_groups)
        real_frame_count = len(base_channel_tps)

        idx_tp_variable.value = base_channel_tps
        self.base_channel_tps = base_channel_tps
        # REAL_FRAME_COUNT_VARIABLE.value = int(real_frame_count)
        # REQUIRED_FRAME_COUNT_VARIABLE.value = int(required_frame_count)

        error_rate = ((real_frame_count - required_frame_count) / required_frame_count) * 100

        # 异步任务提交
        for idx, frame in enumerate(res):
            tasks.append(asyncio.create_task(self.async_rename(idx, frame)))

        await asyncio.gather(*tasks)
        return True, error_rate

    async def async_rename(self, idx, frame):
        try:
            root_dir = self.output_path.joinpath(str(idx))
            os.makedirs(root_dir, exist_ok=True)  # 修复参数错误

            for item in frame:
                for channel, file in item.items():
                    new_file = root_dir.joinpath(f"{channel}{Path(file).suffix}")
                    if not new_file.exists():
                        await asyncio.to_thread(shutil.copy, file, new_file)
        except Exception as e:
            logger.error(f"Error during renaming: {e}")  # 捕获异常并记录日志
            raise

    async def base64_encode_img(self):
        # 确保输出目录存在
        self.check_path.mkdir(parents=True, exist_ok=True)

        # 获取所有帧文件夹路径
        frame_folders = sorted(
            [f for f in self.output_path.iterdir() if f.is_dir()],
            key=lambda x: int(x.name)
        )
        total_frames = len(frame_folders)
        frames_per_file = 30

        for file_idx, start_idx in enumerate(range(0, total_frames, frames_per_file)):
            end_idx = min(start_idx + frames_per_file, total_frames)
            frame_group = frame_folders[start_idx:end_idx]

            encoded_images = {}
            # 修改点：使用全局连续索引
            for group_idx, frame_folder in enumerate(frame_group):
                global_index = start_idx + group_idx  # 计算全局序号
                frame_images = {}

                # 遍历帧文件夹中的所有图片
                for img_path in frame_folder.iterdir():
                    if img_path.is_file() and img_path.suffix in ['.jpg', '.png']:
                        with open(img_path, 'rb') as img_file:
                            encoded_image = base64.b64encode(img_file.read()).decode('utf-8')
                            frame_images[img_path.stem] = encoded_image

                # 关键修改：使用全局序号作为键（字符串格式）
                encoded_images[str(global_index)] = frame_images

            # 写入JSON文件
            output_file_path = self.check_path.joinpath(f'{file_idx}.json')
            with open(output_file_path, 'w') as json_file:
                json.dump(encoded_images, json_file, indent=4)

            logger.info(f"Encoded frames {start_idx} to {end_idx - 1} saved to {output_file_path}")


    async def transcode_img_to_mp4(self):
        logger.info("Transcoding frames to MP4 with libx265 encoding (all keyframes)")

        # 确保输出目录存在
        self.check_path.mkdir(parents=True, exist_ok=True)

        # 获取所有帧文件夹路径并按数字排序
        frame_folders = sorted(
            [f for f in self.output_path.iterdir() if f.is_dir()],
            key=lambda x: int(x.name)
        )

        if not frame_folders:
            logger.warning("No frame folders found")
            return

        # 定义6个部位的图片名称映射
        body_parts = {key: f"{key}.{'jpg' if 'color' in key else 'png'}" for key in self.camera_files.keys()}

        # 为每个部位创建视频
        for part_name, filename in body_parts.items():
            await self.create_video_for_part(part_name, filename, frame_folders)

    async def create_video_for_part(self, part_name, filename, frame_folders):
        """为特定部位创建使用libx265编码且全关键帧的视频"""
        try:
            # 收集该部位所有图片路径
            image_paths = []
            for folder in frame_folders:
                img_path = folder / filename
                if img_path.exists():
                    image_paths.append(str(img_path))
                else:
                    logger.warning(f"Missing image: {img_path}")
                    continue

            if not image_paths:
                logger.error(f"No images found for {part_name}")
                return


            # 使用优化的方法创建视频
            await self.create_with_opencv_fallback(part_name, image_paths)

            logger.info(f"Successfully created libx264 video for {part_name}")

        except Exception as e:
            logger.error(f"Error creating video for {part_name}: {str(e)}")
            raise



    async def create_with_opencv_fallback(self, part_name, image_paths):
        """使用OpenCV备选方案（如果moviepy不可用）"""

        # 创建临时目录存储中间文件
        with tempfile.TemporaryDirectory() as temp_dir:
            # 第一步：先用OpenCV创建未压缩的中间视频
            first_image = cv2.imread(image_paths[0])
            if first_image is None:
                raise ValueError(f"Cannot read first image: {image_paths[0]}")

            height, width = first_image.shape[:2]
            size = (width, height)

            # 创建临时avi文件（未压缩）
            temp_avi = os.path.join(temp_dir, "temp.avi")
            fourcc = cv2.VideoWriter_fourcc(*'HFYU')  # 未压缩编码
            fps = self.fps or 30

            out = cv2.VideoWriter(temp_avi, fourcc, fps, size)

            try:
                for img_path in image_paths:
                    frame = cv2.imread(img_path)
                    if frame is not None:
                        if frame.shape[:2] != (height, width):
                            frame = cv2.resize(frame, size)
                        out.write(frame)
            finally:
                out.release()

            # 第二步：使用FFmpeg转换为libx265（全关键帧）
            output_file = self.output_path / f"{part_name}.mp4"

            # ffmpeg_cmd = [
            #     'ffmpeg', '-y', '-i', temp_avi,
            #     '-c:v', 'libx265',
            #     '-x265-params', 'keyint=1:min-keyint=1:bframes=0:ref=1',
            #     '-preset', 'medium',
            #     '-crf', '23',
            #     str(output_file)
            # ]
            # 判断是什么系统，win还是linux

            vf = ''
            # if sys.platform == 'win32':
            #     vf = 'drawtext=fontfile=msyh.ttc:text=\'%{eif\:n+1\:d}\':fontcolor=white:fontsize=200:x=w-tw-200'
            # elif sys.platform == 'linux':
            #     vf = 'drawtext=fontfile=DejaVuSansMono.ttf:text=\'%{eif\:n+1\:d}\':fontcolor=white:fontsize=200:x=w-tw-200'

            config_path = os.environ.get('CONFIG_PATH', '.')

            if sys.platform == 'win32':
                # 构建完整的字体文件路径
                font_path = os.path.join(config_path, 'msyh.ttc')
                vf = f'drawtext=fontfile={font_path}:text=\'%{{eif\\:n+1\\:d}}\':fontcolor=white:fontsize=200:x=w-tw-200'
            elif sys.platform == 'linux':
                # 构建完整的字体文件路径
                font_path = os.path.join(config_path, 'DejaVuSansMono.ttf')
                vf = f'drawtext=fontfile={font_path}:text=\'%{{eif\\:n+1\\:d}}\':fontcolor=white:fontsize=200:x=w-tw-200'

            if self.video_quality == '0':
                crf = '0'
            elif self.video_quality == '1':
                crf = '18'
            elif self.video_quality == '2':
                crf = '23'
            else:
                crf = '28'
            if self.open_video_frame == '0':
                ffmpeg_cmd = [
                    'ffmpeg', '-y', '-i', temp_avi,
                    '-c:v', 'libx264',
                    '-preset', 'medium',
                    '-crf', crf,
                    str(output_file)
                ]
            else:
                ffmpeg_cmd = [
                    'ffmpeg', '-y', '-i', temp_avi,
                    '-vf', vf,
                    '-c:v', 'libx264',
                    '-preset', 'medium',
                    '-crf', crf,
                    str(output_file)
                ]

            try:
                result = subprocess.run(ffmpeg_cmd, capture_output=True, text=True, check=True)
                logger.info(f"FFmpeg conversion successful for {part_name}")
                # 生成视频成功后，执行ffprobe -v error -select_streams v:0 -show_entries packet=pts_time -of csv=print_section=0 {part_name}.mp4
                pts_time_output = subprocess.run(
                    ['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'packet=pts_time', '-of', 'csv=print_section=0', str(output_file)],
                    capture_output=True, text=True, check=True
                )
                # 解析ffprobe输出，提取pts_time
                pts_times = []
                for line in pts_time_output.stdout.strip().splitlines():
                    if line.strip():
                        pts_times.append(float(line.strip()))
                # 保存pts_time到meta_json
                self.frame_pts_time[part_name] = pts_times
            except subprocess.CalledProcessError as e:
                logger.error(f"FFmpeg conversion failed: {e.stderr}")
                raise
            except FileNotFoundError:
                raise RuntimeError("FFmpeg not found. Please install FFmpeg for libx264 support.")
            finally:
                # 删除临时avi文件
                os.remove(temp_avi)


    async def gen_meta_json(self):
        try:
            meta_json = {
                'min': 1,
                'max': len(self.base_channel_tps),
                'frame_rate': int(self.fps),
                'frame_pts_time': self.frame_pts_time

            }
            write_json(self.meta_json, meta_json)
        except Exception as e:
            logger.error(f"Error in gen_state_json: {e}")
            raise

    async def remove_imgs(self):
        try:
            all_files = [
                file for file in glob.glob(os.path.join(self.output_path, '**', '*'), recursive=True)
                if file.lower().endswith(('.png', '.jpg'))
            ]
            # 删除所有图片文件及其父目录
            # 收集所有父目录
            parent_dirs = set()

            # 删除图片文件并收集父目录
            for file_path in all_files:
                try:
                    os.remove(file_path)
                    logger.debug(f"已删除图片文件: {file_path}")

                    # 收集父目录
                    parent_dir = os.path.dirname(file_path)
                    parent_dirs.add(parent_dir)

                except Exception as e:
                    logger.error(f"删除文件失败 {file_path}: {e}")
                    # 继续删除其他文件

            # 删除父目录（强制删除，包括非空目录）
            for parent_dir in parent_dirs:
                if os.path.exists(parent_dir):
                    try:
                        shutil.rmtree(parent_dir)
                        logger.debug(f"已删除父目录: {parent_dir}")
                    except Exception as e:
                        logger.error(f"删除父目录失败 {parent_dir}: {e}")

            logger.info(f"删除完成: 删除了 {len(all_files)} 个图片文件和 {len(parent_dirs)} 个父目录")
        except Exception as e:
            logger.error(f"Error in remove_imgs: {e}")
            raise