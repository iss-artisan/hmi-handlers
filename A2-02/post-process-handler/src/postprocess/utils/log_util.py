from loguru import logger


class Log:
    @staticmethod
    def get_logger(name):
        # 配置日志格式和输出位置
        logger.add("app.log", format="{time} {level} {message}", level="INFO")
        return logger
