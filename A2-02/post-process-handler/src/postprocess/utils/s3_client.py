from pathlib import Path

import boto3
import configparser
import os
import hashlib
import logging
from datetime import datetime

from boto3.s3.transfer import TransferConfig
from botocore.config import Config as RetryConfig
from botocore.exceptions import ClientError, ConnectionError

from postprocess.utils.config import s3_host, s3_access_key, s3_secret_key, s3_bucket, s3_use_ssl


# ===== 新增：自动查找 s3_config.ini 的函数 =====
def find_s3_config(config_filename: str = "s3_config.ini") -> Path:
    """
    在子项目根目录中查找配置文件。
    假设调用此函数的模块位于 src/<package>/ 目录下，
    则向上回溯三级得到子项目根目录（src/ 的父目录）。
    """
    # 获取当前文件所在目录: .../src/your_package/
    env_path = os.getenv("CONFIG_PATH")
    if env_path is not None:
        config_path = os.path.join(env_path, config_filename)
        if os.path.exists(config_path):
            return Path(config_path)

    current_dir = Path(__file__).parent.resolve()

    # 回溯到子项目根目录: .../subprojects/postprocess/
    # src/your_package/ → src/ → subprojects/postprocess/
    subproject_root = current_dir.parent.parent.parent

    config_path = subproject_root / config_filename
    if not config_path.exists():
        raise FileNotFoundError(
            f"配置文件未找到: {config_path}\n"
            f"请确保 {config_filename} 位于子项目根目录（与 pyproject.toml 同级）"
        )
    return config_path

class CustomS3Client:
    def __init__(self, config_path=None):
        """
        初始化自定义S3客户端

        Args:
            config_path (str): 配置文件路径
        """
        if config_path is None:
            config_path = find_s3_config()  # ← 自动定位
        self.config = self._load_config(config_path)
        self.transfer_config = self._setup_transfer_config()
        self.s3_client = self._create_custom_client()
        self.logger = self._setup_logging()

    def _load_config(self, config_path):
        """加载配置文件"""
        config_path = Path(config_path)  # 确保是 Path 对象
        if not config_path.exists():
            raise FileNotFoundError(f"配置文件 {config_path} 不存在")
        parser = configparser.ConfigParser()
        parser.read(config_path, encoding='utf-8')

        config = {}
        try:
            # S3连接配置
            config['endpoint_url'] = s3_host or parser.get('s3', 'endpoint_url')
            config['aws_access_key_id'] = s3_access_key or parser.get('s3', 'aws_access_key_id')
            config['aws_secret_access_key'] = s3_secret_key or parser.get('s3', 'aws_secret_access_key')
            config['region_name'] = parser.get('s3', 'region_name', fallback='us-east-1')
            config['bucket_name'] = s3_bucket or parser.get('s3', 'bucket_name', fallback='default-bucket')
            if s3_use_ssl:
                if s3_use_ssl.lower() == 'false':
                    config['use_ssl'] = False
                else:
                    config['use_ssl'] = True
            else:
                config['use_ssl'] = parser.getboolean('s3', 'use_ssl', fallback=False)

            # 客户端配置
            config['max_attempts'] = parser.getint('client_config', 'max_attempts', fallback=3)
            config['retry_mode'] = parser.get('client_config', 'retry_mode', fallback='standard')
            config['connect_timeout'] = parser.getint('client_config', 'connect_timeout', fallback=30)
            config['read_timeout'] = parser.getint('client_config', 'read_timeout', fallback=60)
            config['multipart_threshold'] = parser.getint('client_config', 'multipart_threshold',fallback=100 * 1024 * 1024)
            config['multipart_chunksize'] = parser.getint('client_config', 'multipart_chunksize',fallback=10 * 1024 * 1024)
            config['max_concurrency'] = parser.getint('client_config', 'max_concurrency', fallback=10)
            config['max_bandwidth'] = parser.getint('client_config', 'max_bandwidth', fallback=10485760)


        except configparser.NoSectionError as e:
            raise ValueError(f"配置文件中缺少必要部分: {str(e)}")

        return config

    def _setup_transfer_config(self):
        """设置传输配置"""
        transfer_config = TransferConfig(
            multipart_threshold=self.config['multipart_threshold'],
            multipart_chunksize=self.config['multipart_chunksize'],
            max_bandwidth=self.config['max_bandwidth']  # 限制最大带宽为10MB/秒 [9](@ref)
        )
        return transfer_config

    def _create_custom_client(self):
        """创建自定义配置的S3客户端[6,7,8](@ref)"""
        try:
            # 配置重试策略
            retry_config = RetryConfig(
                retries={
                    'max_attempts': self.config['max_attempts'],
                    'mode': self.config['retry_mode']
                },
                connect_timeout=self.config['connect_timeout'],
                read_timeout=self.config['read_timeout']
            )

            client_s3 = boto3.client(
                's3',
                endpoint_url=self.config['endpoint_url'],
                aws_access_key_id=self.config['aws_access_key_id'],
                aws_secret_access_key=self.config['aws_secret_access_key'],
                config=retry_config,
                region_name=self.config['region_name']
            )

            return client_s3
        except Exception as e:
            raise ConnectionError(f"创建S3客户端失败: {str(e)}")

    def _setup_logging(self):
        """设置日志"""
        logger = logging.getLogger('CustomS3Client')
        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            logger.addHandler(handler)
            logger.setLevel(logging.INFO)
        return logger

    def _calculate_file_md5(self, file_path, chunk_size=8192):
        """计算文件的MD5校验和[9](@ref)"""
        hash_md5 = hashlib.md5()
        try:
            with open(file_path, "rb") as f:
                for chunk in iter(lambda: f.read(chunk_size), b""):
                    hash_md5.update(chunk)
            return hash_md5.hexdigest()
        except Exception as e:
            self.logger.error(f"计算文件MD5失败: {str(e)}")
            return None

    def _get_object_metadata(self, bucket_name, object_key):
        """获取对象的元数据"""
        try:
            response = self.s3_client.head_object(Bucket=bucket_name, Key=object_key)
            return response['Metadata'], response['LastModified']
        except ClientError as e:
            self.logger.error(f"获取对象元数据失败: {str(e)}")
            return {}, None


    def check_file(self, local_file_path, s3_object_name, bucket_name=None):
        """
        检查本地文件和远程对象是否一致[9](@ref)

        Args:
            local_file_path (str): 本地文件路径
            s3_object_name (str): S3对象名称
            bucket_name (str): 存储桶名称

        Returns:
            dict: 校验结果
        """
        bucket = bucket_name or self.config['bucket_name']

        if not os.path.exists(local_file_path):
            return {'consistent': False, 'error': '本地文件不存在'}

        try:
            # 获取本地文件信息
            local_size = os.path.getsize(local_file_path)
            local_mtime = datetime.fromtimestamp(os.path.getmtime(local_file_path))
            local_md5 = self._calculate_file_md5(local_file_path)

            # 获取远程对象信息
            metadata, remote_last_modified = self._get_object_metadata(bucket, s3_object_name)
            if not remote_last_modified:
                return {'consistent': False, 'error': '远程对象不存在'}

            remote_size = metadata.get('file_size', 0)
            remote_md5 = metadata.get('file_md5', '')

            # 比较文件属性
            result = {
                'consistent': True,
                'details': {
                    'size_match': local_size == remote_size,
                    'md5_match': local_md5 == remote_md5 if local_md5 and remote_md5 else None,
                    'local_size': local_size,
                    'remote_size': remote_size,
                    'local_md5': local_md5,
                    'remote_md5': remote_md5
                }
            }

            # 判断是否一致
            if not result['details']['size_match']:
                result['consistent'] = False
                result['error'] = f"文件大小不一致: 本地{local_size}字节, 远程{remote_size}字节"
            elif not result['details']['md5_match'] and not self.config['ignore_checksum']:
                result['consistent'] = False
                result['error'] = "文件MD5校验和不匹配"

            return result

        except Exception as e:
            return {'consistent': False, 'error': f"校验过程出错: {str(e)}"}


    def upload_folder_enhanced(self, local_folder_path, s3_folder_path="", bucket_name=None):
        """
        增强版文件夹上传 - 支持并发上传
        """
        import concurrent.futures
        from pathlib import Path

        bucket = bucket_name or self.config['bucket_name']
        local_path = Path(local_folder_path)

        # 收集所有文件路径
        file_paths = []
        for file_path in local_path.rglob('*'):
            if file_path.is_file():
                file_paths.append(file_path)

        def upload_single_file(f_path):
            try:
                relative_path = f_path.relative_to(local_path)
                s3_key = str(Path(s3_folder_path) / relative_path).replace("\\", "/")

                self.s3_client.upload_file(
                    str(f_path),
                    bucket,
                    s3_key,
                    Config=self.transfer_config
                )
                return True, ''
            except Exception as e:
                self.logger.error(f"上传失败 {f_path}: {e}")
                return False, f"上传失败 {f_path}: {e}"

        # 使用线程池并发上传
        with concurrent.futures.ThreadPoolExecutor(max_workers=self.config['max_concurrency']) as executor:
            results = list(executor.map(upload_single_file, file_paths))

        success_count = sum([True for res in results if res[0]])
        failed_messages = [msg for res, msg in results if not res]
        return {'total': len(file_paths), 'success': success_count, 'failed': len(file_paths) - success_count, 'failed_messages': failed_messages}


    def download_folder_enhanced(self, s3_folder_path, local_folder_path, bucket_name=None, file_extensions=None, overwrite=True):
        """
        增强版文件夹下载 - 支持并发下载和多层子文件夹结构

        Args:
            s3_folder_path (str): S3文件夹路径（前缀）
            local_folder_path (str): 本地保存路径
            bucket_name (str): 存储桶名称
            file_extensions (list): 指定下载的文件扩展名，如 ['.ts', '.m3u8', '.vtt']
            overwrite (bool): 是否覆盖已存在的本地文件
        """
        import concurrent.futures
        from pathlib import Path

        bucket = bucket_name or self.config['bucket_name']

        # 确保本地目录存在
        local_path = Path(local_folder_path)
        local_path.mkdir(parents=True, exist_ok=True)

        # 获取S3文件夹下的所有对象
        s3_objects = self._list_s3_objects_recursive(bucket, s3_folder_path)

        if not s3_objects:
            self.logger.warning(f"S3文件夹为空或不存在: {s3_folder_path}")
            return {'total': 0, 'success': 0, 'skipped': 0}

        # 过滤文件类型（如果指定了）
        if file_extensions:
            s3_objects = [oj for oj in s3_objects if Path(oj).suffix.lower() in file_extensions]

        def download_single_object(s3_k):
            try:
                # 计算本地文件路径
                relative_path = s3_k.replace(s3_folder_path, '').lstrip('/')
                local_file_path = local_path / relative_path.replace('/', os.path.sep)

                # 确保本地目录存在
                local_file_path.parent.mkdir(parents=True, exist_ok=True)

                # 检查文件是否已存在（如果不需要覆盖）
                if not overwrite and local_file_path.exists():
                    self.logger.debug(f"文件已存在，跳过下载: {local_file_path}")
                    return 'skipped'

                # 下载文件
                self.s3_client.download_file(
                    bucket,
                    s3_k,
                    str(local_file_path),
                    Config=self.transfer_config
                )

                self.logger.debug(f"下载成功: {s3_k} -> {local_file_path}")
                return 'success', ''

            except Exception as e:
                self.logger.error(f"下载失败 {s3_k}: {str(e)}")
                return 'failed', f"下载失败 {s3_k}: {str(e)}"

        # 使用线程池并发下载
        results = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=self.config['max_concurrency']) as executor:
            results = list(executor.map(download_single_object, s3_objects))
            # # 提交所有下载任务
            # future_to_key = {executor.submit(download_single_object, o): o for o in s3_objects}
            #
            # # 收集结果
            # for future in concurrent.futures.as_completed(future_to_key):
            #     s3_key = future_to_key[future]
            #     try:
            #         result = future.result()
            #         results.append(result)
            #     except Exception as e:
            #         self.logger.error(f"任务异常 {s3_key}: {str(e)}")
            #         results.append('error')

        # 统计结果
        success_count = sum([True for res in results if res[0] == 'success'])
        skipped_count = sum([True for res in results if res[0] == 'skipped'])
        failed_count = sum([True for res in results if res[0] == 'failed'])
        failed_messages = [msg for res, msg in results if res[0] == 'failed']

        self.logger.info(
            f"文件夹下载完成: 总计 {len(s3_objects)} 个文件, "
            f"成功 {success_count}, 跳过 {skipped_count}, 失败 {failed_count}"
        )

        return {
            'total': len(s3_objects),
            'success': success_count,
            'skipped': skipped_count,
            'failed': failed_count,
            'failed_messages': failed_messages
        }

    def _list_s3_objects_recursive(self, bucket_name, prefix):
        """
        递归列出S3文件夹下的所有对象（包括子文件夹）

        Args:
            bucket_name (str): 存储桶名称
            prefix (str): S3前缀（文件夹路径）
        """
        objs = []
        paginator = self.s3_client.get_paginator('list_objects_v2')

        # 确保前缀以/结尾（如果是文件夹）
        if prefix and not prefix.endswith('/'):
            prefix += '/'

        try:
            # 分页获取所有对象
            page_iterator = paginator.paginate(Bucket=bucket_name, Prefix=prefix)

            for page in page_iterator:
                if 'Contents' in page:
                    for ob in page['Contents']:
                        # 排除文件夹标记对象（大小为0且以/结尾的对象）
                        if not (ob['Size'] == 0 and ob['Key'].endswith('/')):
                            objs.append(ob['Key'])

            return objs

        except Exception as e:
            self.logger.error(f"列出S3对象失败: {str(e)}")
            return []

    def check_folder(self, local_folder_path, s3_folder_path, bucket_name=None,
                     check_md5=True, check_size=True, check_existence=True):
        """
        检查本地文件夹和S3文件夹的差异

        Args:
            local_folder_path (str): 本地文件夹路径
            s3_folder_path (str): S3文件夹路径（前缀）
            bucket_name (str): 存储桶名称
            check_md5 (bool): 是否检查文件MD5校验和
            check_size (bool): 是否检查文件大小
            check_existence (bool): 是否检查文件存在性

        Returns:
            dict: 差异统计结果
        """
        from pathlib import Path
        import os

        bucket = bucket_name or self.config['bucket_name']

        # 确保本地文件夹存在
        if not os.path.exists(local_folder_path):
            raise FileNotFoundError(f"本地文件夹不存在: {local_folder_path}")

        if not os.path.isdir(local_folder_path):
            raise ValueError(f"路径不是文件夹: {local_folder_path}")

        self.logger.info(f"开始检查文件夹差异: 本地[{local_folder_path}] vs S3[{s3_folder_path}]")

        # 获取本地文件列表
        local_files = self._get_local_files(local_folder_path)

        # 获取S3文件列表
        s3_objects = self._list_s3_objects_recursive(bucket, s3_folder_path)

        # 转换为相对路径进行比较
        s3_files = set()
        for obj_key in s3_objects:
            # 移除S3文件夹前缀，获取相对路径
            if s3_folder_path and obj_key.startswith(s3_folder_path):
                relative_path = obj_key[len(s3_folder_path):].lstrip('/')
            else:
                relative_path = obj_key
            s3_files.add(relative_path)

        # 获取本地文件的相对路径
        local_path = Path(local_folder_path)
        local_relative_files = set()
        for file_path in local_files:
            relative_path = str(Path(file_path).relative_to(local_path))
            local_relative_files.add(relative_path.replace(os.sep, '/'))

        # 比较文件差异
        only_local = local_relative_files - s3_files
        only_s3 = s3_files - local_relative_files
        common_files = local_relative_files & s3_files

        # 检查共同文件的差异
        different_files = []
        identical_files = []

        if check_size or check_md5:
            for relative_path in common_files:
                local_file_path = local_path / relative_path.replace('/', os.sep)
                s3_key = str(Path(s3_folder_path) / relative_path).replace("\\", "/").lstrip('/')

                is_identical = self._compare_file_with_s3(
                    str(local_file_path), s3_key, bucket,
                    check_size=check_size, check_md5=check_md5
                )

                if is_identical:
                    identical_files.append(relative_path)
                else:
                    different_files.append(relative_path)

        # 统计结果
        total_files = len(local_relative_files) + len(only_s3)
        diff_count = len(only_local) + len(only_s3) + len(different_files)

        result = {
            'total_files': total_files,
            'identical_files': len(identical_files),
            'different_files': diff_count,
            'only_local': len(only_local),
            'only_s3': len(only_s3),
            'content_different': len(different_files)
        }

        return result

    def _get_local_files(self, local_folder_path):
        """
        递归获取本地文件夹中的所有文件路径

        Args:
            local_folder_path (str): 本地文件夹路径

        Returns:
            list: 文件路径列表
        """
        local_files = []
        for root, dirs, files in os.walk(local_folder_path):
            for file in files:
                full_path = os.path.join(root, file)
                local_files.append(full_path)
        return local_files

    def _compare_file_with_s3(self, local_file_path, s3_key, bucket_name,
                              check_size=True, check_md5=True):
        """
        比较本地文件和S3对象的内容是否一致

        Args:
            local_file_path (str): 本地文件路径
            s3_key (str): S3对象键
            bucket_name (str): 存储桶名称
            check_size (bool): 是否检查大小
            check_md5 (bool): 是否检查MD5

        Returns:
            bool: 是否一致
        """
        try:
            # 检查文件大小
            if check_size:
                local_size = os.path.getsize(local_file_path)
                s3_metadata = self.s3_client.head_object(Bucket=bucket_name, Key=s3_key)
                s3_size = s3_metadata['ContentLength']

                if local_size != s3_size:
                    return False

            # 检查MD5校验和
            if check_md5:
                local_md5 = self._calculate_file_md5(local_file_path)

                # 获取S3对象的ETag（通常是MD5）
                s3_metadata = self.s3_client.head_object(Bucket=bucket_name, Key=s3_key)
                s3_etag = s3_metadata['ETag'].strip('"')

                # 对于小文件，ETag就是MD5；对于大文件（分块上传），ETag不是MD5
                # 这里我们简单比较，对于大文件可能需要特殊处理
                if local_md5 and s3_etag and len(s3_etag) == 32:  # 标准MD5长度
                    if local_md5 != s3_etag:
                        return False

            return True

        except Exception as e:
            self.logger.warning(f"比较文件失败 {local_file_path} vs {s3_key}: {str(e)}")
            return False

    def delete_romete_folder(self, s3_folder_path, bucket_name=None):
        """
        删除S3存储桶中指定文件夹（前缀）下的所有对象。

        Args:
            s3_folder_path (str): 要删除的S3文件夹路径（前缀）。
            bucket_name (str, optional): 存储桶名称。如果为None，则使用配置中的默认存储桶。

        Returns:
            dict: 包含删除操作结果的字典。结构如下：
                {
                    'total_objects': 找到的对象总数,
                    'deleted': 成功删除的对象数量,
                    'failed': 删除失败的对象数量,
                    'errors': 失败信息列表（如果有）
                }

        Raises:
            ValueError: 当`s3_folder_path`为空或未提供时。
            ClientError: 当S3 API调用失败时。
        """
        bucket = bucket_name or self.config['bucket_name']

        # 输入验证
        if not s3_folder_path:
            raise ValueError("参数 's3_folder_path' 不能为空。")

        # 确保前缀格式正确（可选，便于列表操作）
        # 注意：list_objects_v2 对前缀是否以 '/' 结尾的行为是包容的，这里统一处理
        prefix = s3_folder_path.rstrip('/') + '/'

        # 1. 递归列出该前缀下的所有对象
        objects_to_delete = self._list_s3_objects_recursive(bucket, prefix)
        total_objects = len(objects_to_delete)

        if total_objects == 0:
            self.logger.warning(f"S3路径下未找到任何对象: s3://{bucket}/{prefix}")
            return {
                'total': 0,
                'success': 0,
                'failed': 0,
                'failed_messages': []
            }

        self.logger.info(f"找到 {total_objects} 个待删除对象。")

        deleted_count = 0
        failed_count = 0
        error_messages = []

        # S3 的 delete_objects API 一次最多删除1000个对象，需要分批处理
        batch_size = 1000
        for i in range(0, total_objects, batch_size):
            batch = objects_to_delete[i:i + batch_size]
            delete_keys = [{'Key': key} for key in batch]

            try:
                response = self.s3_client.delete_objects(
                    Bucket=bucket,
                    Delete={'Objects': delete_keys, 'Quiet': False}  # Quiet=False 会返回删除结果详情
                )

                # 处理响应
                if 'Deleted' in response:
                    deleted_count += len(response['Deleted'])
                    self.logger.debug(f"批量删除成功: {len(response['Deleted'])} 个对象。")

                if 'Errors' in response:
                    failed_count += len(response['Errors'])
                    for error in response['Errors']:
                        error_msg = f"Key: {error.get('Key')}, Code: {error.get('Code')}, Message: {error.get('Message')}"
                        error_messages.append(error_msg)
                        self.logger.error(f"删除对象失败 - {error_msg}")

            except Exception as e:
                # 记录整个批量的失败
                failed_count += len(batch)
                batch_error_msg = f"批量删除操作异常: {str(e)}"
                error_messages.append(batch_error_msg)
                self.logger.error(batch_error_msg)

        # 3. 返回结果
        result = {
            'total': total_objects,
            'success': deleted_count,
            'failed': failed_count,
            'failed_messages': error_messages
        }

        return result



