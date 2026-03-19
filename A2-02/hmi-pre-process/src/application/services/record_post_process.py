from __future__ import annotations

from decimal import Decimal

from loguru import logger
from core.error_codes import Errors
from core.exceptions import AppError
from infrastructure.preprocess.meta import (
    Status,
    update_process_result,
    calculate_folder_size,
    create_meta_info,
)
from infrastructure.preprocess.parameters import create_parameters
from infrastructure.preprocess.camera import create_camera, check_fps
from infrastructure.preprocess.integrity import check_file_integrity
from infrastructure.preprocess.mcap_to_h5 import write_mcap_to_h5


def record_post_process(ctx: dict) -> None:
    """
    预处理流水线（同步函数）。

    ctx 由服务端在开始预处理时下发（不再查 DB、不再需要 uuid/episodeToken）：
    - episode_id
    - local_path
    - begin_time / prehead_end_time / end_time
    - task_id / job_id / text（可选）
    """
    record_path = None
    try:
        record_path = ctx.get("local_path")
        if not record_path:
            # 没有本地路径，直接视为请求错误
            raise AppError(Errors.BAD_REQUEST, "localPath 为空")

        # 创建 meta_info.json
        try:
            create_meta_info(record_path, ctx)
        except Exception as e:
            raise AppError(Errors.PREPROCESS_META_FAILED, detail=str(e))

        # 创建 parameters 目录及相关文件
        try:
            create_parameters(record_path)
        except Exception as e:
            raise AppError(Errors.PREPROCESS_PARAMETERS_FAILED, detail=str(e))

        # 创建 camera 相关信息（包括 fps 字段写入 meta_info.json）
        try:
            start_s = Decimal(str(ctx["countdown_end_time_ms"])) / Decimal("1000")
            end_s = Decimal(str(ctx["end_time_ms"])) / Decimal("1000")
            create_camera(start_s, end_s, record_path)
        except Exception as e:
            raise AppError(Errors.PREPROCESS_CAMERA_FAILED, detail=str(e))

        # 解析 mcap 文件并写入 h5 文件（内部已将异常包装为 MCAP_PARSE_FAILED）
        write_mcap_to_h5(record_path)

        # 计算文件夹大小
        try:
            calculate_folder_size(record_path)
        except Exception as e:
            raise AppError(Errors.PREPROCESS_FILESIZE_FAILED, detail=str(e))

        # 检查文件完整性
        try:
            check_file_integrity(record_path)
        except Exception as e:
            raise AppError(Errors.PREPROCESS_INTEGRITY_FAILED, detail=str(e))

        # 检查 fps 是否符合要求
        try:
            check_fps(record_path)
        except Exception as e:
            raise AppError(Errors.PREPROCESS_FPS_FAILED, detail=str(e))

        # 更新处理结果
        update_process_result(record_path, Status.SUCCESS)
        logger.info("预处理完成")
    except Exception as e:
        # 这里仅负责记录失败并更新本地 meta_info.json，具体错误码/信息由上层统一汇总并上报 Agent。
        logger.exception(f"预处理失败: {e}")
        if record_path:
            try:
                update_process_result(record_path, Status.FAILURE)
            except Exception:
                # 如果连失败状态都无法写入，就只保留日志，不再遮蔽原始异常。
                logger.warning("写入预处理失败状态到 meta_info.json 时出错", exc_info=True)
        # 将异常继续抛给上层，由 PreprocessService 统一按“预处理失败”处理并上报 Agent。
        raise
