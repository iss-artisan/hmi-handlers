from pathlib import Path

from postprocess.frame.a202.state_a2_02 import State
from postprocess.utils.file_util import parsing_meta_info
from postprocess.utils.log_util import Log
from postprocess.utils.variables import idx_tp_variable

logger = Log.get_logger(__name__)
#@async_log_execution_time
async def process_state_main(local_data_path: str, local_algorithm_path: str, local_check_path: str):
    # 1. 解析 meta_info数据
    meta_info = await parsing_meta_info(local_data_path + "/meta_info.json")
    logger.info("Processing state data")
    state = State(meta_info, Path(local_data_path), Path(local_algorithm_path), Path(local_check_path), idx_tp_variable.value)

    (res, msg) = await state.check_h5()
    logger.warning('check_h5 finish')
    if not res:
        return "07030005", msg
    data = await state.get_structure_data()
    logger.warning('get_structure_data finish')
    logger.warning('async_write_h5 start')
    state.async_write_h5(data)
    logger.warning('async_write_h5 finish')
    logger.warning('gen_state_json start')
    await state.gen_state_json()
    logger.warning('gen_state_json finish')
    # logger.warning('gen_meta_json start')
    # await state.gen_meta_json()
    # logger.warning('gen_meta_json finish')
    return "0", "success"