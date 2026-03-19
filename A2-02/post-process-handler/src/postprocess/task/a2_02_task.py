import time

from postprocess.frame.a202.frame_executor_a2_02 import compose_frame_main
from postprocess.frame.a202.state_executor_a2_02 import process_state_main
from postprocess.utils.log_util import Log

logger = Log.get_logger(__name__)


async def handle_ad02_02_task(
        local_data_path: str,
        local_check_path: str,
        local_algorithm_path: str,
        video_quality: int,
) :
    logger.info("Handling a2-a202 task")
    res, msg = await compose_frame_data(local_data_path, local_algorithm_path, local_check_path, video_quality)
    if res != "0":
        return res, msg
    res, msg = await process_state_data(local_data_path, local_algorithm_path, local_check_path)
    return res, msg

#@async_log_execution_time
async def compose_frame_data(local_data_path: str, local_algorithm_path: str, local_check_path: str, video_quality: int):
    logger.info("Composing frame data")
    start = time.time()

    res, msg = await compose_frame_main(local_data_path, local_algorithm_path, local_check_path, video_quality)

    logger.warning(f'''已组帧完成,本地路径为:{local_algorithm_path},耗时: {time.time() - start:.2f}s''')
    return res, msg

#@async_log_execution_time
async def process_state_data(local_data_path: str, local_algorithm_path: str, local_check_path: str):
    logger.info("Processing state data")
    start = time.time()
    res, msg = await process_state_main(local_data_path, local_algorithm_path, local_check_path)

    logger.warning(f'''已处理完成,本地路径为:{local_algorithm_path},耗时: {time.time() - start:.2f}s''')
    return res, msg