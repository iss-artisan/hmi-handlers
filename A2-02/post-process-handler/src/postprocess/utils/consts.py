from enum import Enum


class TaskType(Enum):
    TaskTypeGenie = 'GENIE'
    TaskTypeArtisan01 = 'Artisan 01'
    TaskTypeArtisan02 = 'Artisan 02'
    TaskTypeA2_01 = 'A2-01'
    TaskTypeArtisan02_02 = 'Artisan 0202'
    TaskTypeA2_02 = 'A2-02'
    TaskTypeAgibotA2 = 'agibot-a2'


class PrefectContextVariable(Enum):
    VIEW_CONFIG = 'view_config'
    IMG_EMPTY = 'img_empty'
    IDX_TP = 'idx_tp'
    AFTER_FRAME_DROP_RATE = 'after_frame_drop_rate'
    FILTERED_CHANNEL_FRAME_DROP_RATE = 'filtered_channel_frame_drop_rate'
    FILTERED_CHANNELS = 'filtered_channels'
    META = 'meta'
    REAL_FRAME_COUNT = 'real_frame_count'
    REQUIRED_FRAME_COUNT = 'required_frame_count'
    VERSION = 'version'
    SINGLE_DROP_FRAME_RATE = 'single_drop_frame_rate'
    INTERPOLATE_INFO = 'interpolate_info'