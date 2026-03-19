from pathlib import Path

from postprocess.frame.a202.frame_a2_02 import FrameA202
from postprocess.utils.file_util import parsing_meta_info
from postprocess.utils.log_util import Log

logger = Log.get_logger(__name__)

async def compose_frame_main(original_data_path, frame_data_path, check_path, video_quality):
    logger.info("Composing frame data")

    # 1. 解析 meta_info数据
    meta_info = await parsing_meta_info(original_data_path + "/meta_info.json")

    # 2. 根据meta_info信息，提取original_data_path下对应的文件夹中符合时间段内的关键帧图片
    frame = FrameA202(meta_info=meta_info, raw_data_path=Path(original_data_path), output_path=Path(frame_data_path), check_path=Path(check_path), video_quality=video_quality)
    await frame.set_camera_info()
    if frame.base_channel not in frame.cameras:
        logger.error(f"基准通道{frame.base_channel}中不存在camera文件")
        return "07030005", f"基准通道{frame.base_channel}中不存在camera文件"
    await frame.clip()
    await frame.set_camera_info()
    # 3. 检验提取出的关键帧图片是否符合整体时间段的fps要求，每一帧的时间偏差是否满足要求，不满足要求的帧图片是否能能够进行补帧
    (res, msg) = frame.channal_frame_rate_calculate()
    if not res:
        logger.error(f"Frame rate check failed: {msg}")
        return "07030005", f"帧率校验失败: {msg}"
    (res, msg) = frame.channel_frame_interval_calculate()
    if not res:
        logger.error(f"Frame interval check failed: {msg}")
        return "07030005", f"帧间隔校验失败: {msg}"
    await frame.base_channel_interpolation_frames()
    # 4. 将提取出的关键帧图片进行拼接，生成新的视频文件，并保存到frame_data_path下
    frames = await frame.frame()
    await frame.write_img(frames, True)

    # 5. 将提取出的关键帧图片进行base64编码，并将编码数据按每30帧一个json文件保存到check_path下
    # await frame.base64_encode_img()
    await frame.transcode_img_to_mp4()
    logger.warning('gen_meta_json start')
    await frame.gen_meta_json()
    logger.warning('gen_meta_json finish')
    await frame.remove_imgs()
    # data_process = {
    #     'drop_frame_rate': frame.drop_frame_rate_res,
    #     'single_drop_frame_rate': frame.single_drop_frame_rate_res,
    #     'meta': meta_info,
    #     'real_frame_count': frame.real_frame_count_res,
    #     'required_frame_count': frame.required_frame_count_res,
    # }
    return "0", "success"

