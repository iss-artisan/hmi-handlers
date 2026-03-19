import os

#from postprocess.utils.func import sync_log_execution_time
from postprocess.utils.log_util import Log
from postprocess.utils.s3_client import CustomS3Client

logger = Log.get_logger(__name__)
s3_client = CustomS3Client()

# @sync_log_execution_time
def upload_to_remote(source_path, dest_path):
    """
    使用 CustomS3Client 上传文件到远程存储。
    """
    if not source_path or not dest_path:
        logger.error("Source path or destination path is None")
        return False

    try:
        logger.info('upload is running...')
        res = s3_client.upload_folder_enhanced(source_path, dest_path)

        if res['total'] == res['success']:
            logger.info('Rclone upload successful')
            return 0, ""
        else:
            logger.error(f'upload failed: {res["failed_messages"]}')
            time.sleep(3)
            check_res = s3_client.check_folder(source_path, dest_path)
            if check_res['different_files'] == 0:
                logger.info('check successful, no different files')
                return 0, ""
            else:
                logger.error('upload failed after retry')
                res = s3_client.upload_folder_enhanced(source_path, dest_path)
                if res['total'] == res['success']:
                    logger.info('upload successful after retry')
                    return 0, ""
                else:
                    logger.error(f'Rclone upload failed after retry: {res["failed_messages"]}')
                    time.sleep(3)
                    check_res = s3_client.check_folder(source_path, dest_path)
                    if check_res['different_files'] == 0:
                        logger.info('check successful, no different files')
                        return 0, ""
                    else:
                        logger.error('upload failed after retry, check failed')
                        return 1, res['failed_messages']
    except Exception as e:
        logger.error(f'Error during upload: {e}')
        return 1, str(e)

# @sync_log_execution_time
def download_to_local(source_path, dest_path):
    """
    使用 rclone 下载文件到本地。
    """
    if not source_path or not dest_path:
        logger.error("Source path or destination path is None")
        return 1, "Source path or destination path is None"

    try:
        os.makedirs(os.path.dirname(dest_path), exist_ok=True)
        res = s3_client.download_folder_enhanced(source_path, dest_path)

        if res['total'] == res['success']:
            logger.info('download successful')
            return 0, ""
        else:
            logger.error(f'download failed: {res["failed_messages"]}')
            logger.info('check is running...')
            check_res = s3_client.check_folder(source_path, dest_path)
            if check_res['different_files'] == 0:
                logger.info('check successful, no different files')
                return 0, ""
            else:
                logger.error('download failed, retrying now...')
                res = s3_client.download_folder_enhanced(source_path, dest_path)
                if res['total'] == res['success']:
                    logger.info('download successful after retry')
                    return 0, ""
                else:
                    logger.error(f'download failed after retry: {res["failed_messages"]}')
                    logger.info('check is running...')
                    check_res = s3_client.check_folder(source_path, dest_path)
                    if check_res['different_files'] == 0:
                        logger.info('check successful, no different files')
                        return 0, ""
                    else:
                        logger.error('check failed')
                        return 1, res['failed_messages']

    except Exception as e:
        logger.error(f'Error during download: {e}')
        return 1, str(e)

def delete_from_remote(source_path):
    """
    使用 CustomS3Client 删除远程存储中的文件。
    """
    if not source_path:
        logger.error("Source path is None")
        return False

    try:
        logger.info('delete is running...')
        res = s3_client.delete_romete_folder(source_path)

        if res['success'] == res['total']:
            logger.info('delete successful')
            return 0, ""
        else:
            logger.error(f'delete failed: {res["failed_messages"]}')
            return 1, res['failed_messages']

    except Exception as e:
        logger.error(f'Error during delete: {e}')
        return 1, str(e)