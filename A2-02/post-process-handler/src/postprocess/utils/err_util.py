"""
统一错误码和错误信息工具类 (简化版)
功能：内置错误码配置，并提供查询方法。
"""

from typing import Dict, Tuple, Optional


class ErrorUtil:
    """错误码工具类"""

    # ---------- 固定配置区 ----------
    # 模块ID映射表 (模块名 -> 模块ID)
    MODULE_ID_MAP: Dict[str, str] = {
        "post-process-handler": "0703",  # 数据后处理模块
    }

    # 错误码信息映射表
    # 结构: {完整错误码: {"chinese": 中文描述, "english": 英文描述}}
    ERROR_CODE_MAP: Dict[str, Dict[str, str]] = {
        # 模块: post-process-handler (0703)
        # 子模块: 无 (0)
        "07030001": {
            "chinese": "未知异常: {detail}",
            "english": "Unhandled exception: {detail}"
        },
        "07030002": {
            "chinese": "下载s3文件失败: {detail}",
            "english": "Failed to download file from S3: {detail}"
        },
        "07030003": {
            "chinese": "上传s3文件失败: {detail}",
            "english": "Failed to upload file to S3: {detail}"
        },
        "07030004": {
            "chinese": "S3服务操作失败: {detail}",
            "english": "S3 service operation failed: {detail}"
        },
        "07030005": {
            "chinese": "本体后处理数据失败: {detail}",
            "english": "Failed to post-process-handler data: {detail}"
        },
        "07030006": {
            "chinese": "任务参数校验失败: {detail}",
            "english": "Task parameter validation failed: {detail}"
        },
        # 可根据需要继续在此添加更多错误码...
        # 格式: "070300XX": {"chinese": "...", "english": "..."}
    }
    # ---------- 配置区结束 ----------

    @classmethod
    def get_error(cls, error_code: str, language: str = "chinese", **kwargs) -> Tuple[str, str]:
        """
        获取指定错误码的完整错误码字符串和错误信息。

        Args:
            error_code: 错误码，支持完整8位码(如"07030001")或后4位序号(如"0001")
            language: 返回信息的语言，"chinese"(默认) 或 "english"
            **kwargs: 用于格式化错误信息中的占位符，如 {detail}、{operation} 等

        Returns:
            Tuple[str, str]: (完整8位错误码, 格式化后的错误信息)

        Raises:
            ValueError: 当错误码不存在时
        """
        # 1. 标准化错误码为完整8位
        full_code = cls._standardize_error_code(error_code)

        # 2. 查找错误配置
        error_config = cls.ERROR_CODE_MAP.get(full_code)
        if error_config is None:
            raise ValueError(f"错误码 '{error_code}' (标准化后: '{full_code}') 不存在于配置中")

        # 3. 获取对应语言的错误信息模板
        msg_template = error_config.get(language, error_config["chinese"])

        # 4. 格式化信息（如果模板包含占位符且提供了kwargs）
        try:
            formatted_msg = msg_template.format(**kwargs) if kwargs else msg_template
        except KeyError as e:
            # 占位符与参数不匹配时，退回原模板
            formatted_msg = msg_template
        except (ValueError, TypeError):
            formatted_msg = msg_template

        return full_code, formatted_msg

    @classmethod
    def get_error_simple(cls, error_code: str, **kwargs) -> str:
        """
        快速获取中文错误信息（常用场景的快捷方法）。

        Args:
            error_code: 错误码
            **kwargs: 格式化参数

        Returns:
            str: 格式化后的中文错误信息
        """
        _, msg = cls.get_error(error_code, language="chinese", **kwargs)
        return msg

    @classmethod
    def _standardize_error_code(cls, code: str) -> str:
        """
        将输入的错误码标准化为完整的8位十六进制字符串。

        Args:
            code: 用户输入的错误码

        Returns:
            str: 8位完整错误码，大写
        """
        # 移除可能的空白和0x前缀
        code_clean = code.strip().upper().replace("0X", "")

        # 情况1: 已经是8位完整码，直接返回
        if len(code_clean) == 8 and all(c in '0123456789ABCDEF' for c in code_clean):
            return code_clean

        # 情况2: 假设是4位错误序号，需要补上前缀"0703"+"0"
        # 根据您的示例，模块"data-post-process-handler"固定为"0703"，子模块"无"固定为"0"
        if len(code_clean) <= 4:
            # 补零到4位作为错误序号
            error_number = code_clean.zfill(4)
            # 组合成完整错误码: 模块ID(2位) + 子模块ID(1位) + 错误序号(4位)
            return f"0703{error_number}"  # 模块"0703"，子模块"0"

        # 情况3: 其他无法识别的格式，尝试补零到8位
        return code_clean.zfill(8)

    @classmethod
    def is_error_code_exists(cls, error_code: str) -> bool:
        """
        检查错误码是否存在。

        Args:
            error_code: 错误码

        Returns:
            bool: 是否存在
        """
        try:
            full_code = cls._standardize_error_code(error_code)
            return full_code in cls.ERROR_CODE_MAP
        except Exception:
            return False

    @classmethod
    def get_all_errors(cls, language: str = "chinese") -> Dict[str, str]:
        """
        获取所有已配置的错误码和信息。

        Args:
            language: 信息语言，"chinese" 或 "english"

        Returns:
            Dict[str, str]: {完整错误码: 错误信息}
        """
        result = {}
        for code, config in cls.ERROR_CODE_MAP.items():
            msg = config.get(language, config["chinese"])
            result[code] = msg
        return result


# 提供模块级别的快捷函数，方便使用
def get_error(error_code: str, language: str = "chinese", **kwargs) -> Tuple[str, str]:
    """快捷函数：获取错误码和信息"""
    return ErrorUtil.get_error(error_code, language, **kwargs)


def get_error_simple(error_code: str, **kwargs) -> Tuple[int, str]:
    """快捷函数：快速获取中文错误信息"""
    # 将十六进制错误码转换为十进制
    decimal_code = int(error_code, 16)
    return decimal_code, ErrorUtil.get_error_simple(error_code, **kwargs)


def is_error_code_exists(error_code: str) -> bool:
    """快捷函数：检查错误码是否存在"""
    return ErrorUtil.is_error_code_exists(error_code)