from __future__ import annotations


class Ros2CdrDeserializer:
    """
    仅使用 ROS2 Python 环境反序列化 CDR：
    - rosidl_runtime_py.utilities.get_message
    - rclpy.serialization.deserialize_message

    说明：当你明确“从环境中拿取 ros2 type”时，这个类就是唯一实现。
    """

    def __init__(self) -> None:
        try:
            import rclpy  # noqa: F401
            from rosidl_runtime_py.utilities import get_message  # noqa: F401
            from rclpy.serialization import deserialize_message  # noqa: F401
        except Exception as e:
            raise RuntimeError(
                "当前环境缺少 ROS2 Python 依赖（rclpy/rosidl_runtime_py），无法解析 MCAP"
            ) from e

    def deserialize(self, cdr: bytes, type_str: str):
        from rosidl_runtime_py.utilities import get_message
        from rclpy.serialization import deserialize_message

        msg_cls = get_message(type_str)
        return deserialize_message(cdr, msg_cls)
