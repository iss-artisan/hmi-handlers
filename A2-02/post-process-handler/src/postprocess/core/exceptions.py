from fastapi import HTTPException, status
from typing import Any, Dict


class PostProcessException(HTTPException):
    """后处理异常基类"""

    def __init__(
            self,
            status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail: Any = None,
            headers: Dict[str, str] | None = None,
    ):
        super().__init__(status_code=status_code, detail=detail, headers=headers)


class TaskNotFoundException(PostProcessException):
    """任务不存在异常"""

    def __init__(self, episode_id: int):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Episode ID {episode_id} 对应的任务不存在"
        )


class TaskAlreadyRunningException(PostProcessException):
    """任务已在运行异常"""

    def __init__(self, episode_id: int):
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Episode ID {episode_id} 的任务已在运行中"
        )


class TaskNotRunningException(PostProcessException):
    """任务未运行异常"""

    def __init__(self, episode_id: int):
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Episode ID {episode_id} 的任务未在运行中"
        )


class InvalidVideoQualityException(PostProcessException):
    """无效视频质量异常"""

    def __init__(self, quality: int):
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"视频质量 {quality} 无效，有效值为: 1(无损), 2(超清), 3(高清), 4(流畅)"
        )


class PathNotFoundException(PostProcessException):
    """路径不存在异常"""

    def __init__(self, path: str):
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"路径不存在: {path}"
        )