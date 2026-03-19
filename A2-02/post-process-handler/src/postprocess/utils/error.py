from enum import Enum

from postprocess.utils.config import single_drop_rate, base_channel, single_interval, after_frame_drop_rate


class FrameErr(Enum):
    DropFrameTooHigh = '丢帧率100%,无法组帧'
    MISSING_BASE_CHANNEL = f'''缺少基准通道{base_channel}'''
    SINGLE_DROP_FRAME_RATE_INVALID = f'''单通道丢帧率>={single_drop_rate}%'''
    SINGLE_INTERVAL_INVALID = f'''单通道前后帧时间戳差值>={int(single_interval) / 1000000}ms'''
    INVALID_DROP_RATE = f'''组帧后丢帧率>={after_frame_drop_rate}%,丢帧率为'''
    HEAD_DEPTH_DROP_RATE_INVALID = '{} 丢帧率>={}%,丢帧率为{}%'
    DEFAULT_MSG = 'success'