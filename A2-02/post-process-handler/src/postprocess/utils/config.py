import os


frame_groups: str = os.environ.get('FRAME_GROUPS', '30')
review_bucket: str = os.environ.get('REVIEW_BUCKET', 'shucai')
filtered_channels: str = os.environ.get('FILTERED_CHANNELS', '["head_depth"]')
base_channel: str = os.environ.get('BASE_CHANNEL', 'head_color')
single_drop_rate: str = os.environ.get('SINGLE_DROP_RATE', '3.33')
single_interval: str = os.environ.get('SINGLE_INTERVAL', '103000000')
interval_threshold: str = os.environ.get('INTERVAL_THRESHOLD', '70000000')
frame_threshold: str = os.environ.get('FRAME_THRESHOLD', '66700000')
after_frame_drop_rate: str = os.environ.get('AFTER_FRAME_DROP_RATE', '1.67')
camera = os.environ.get('CAMERA', 'camera')
open_video_frame_number = os.environ.get('OPEN_VIDEO_FRAME_NUMBER', '0')