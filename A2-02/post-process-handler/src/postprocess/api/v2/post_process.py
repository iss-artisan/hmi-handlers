import asyncio

from fastapi import APIRouter, Depends, HTTPException, status
from typing import Dict, Any

from postprocess.models.schemas import (
    PostProcessStartRequest,
    PostProcessStopRequest,
    StandardResponse,
    TaskStatus
)
from postprocess.services.post_process_service import post_process_service
from postprocess.core.exceptions import PostProcessException

router = APIRouter()


@router.post(
    "/post_process_start",
    response_model=StandardResponse,
    status_code=status.HTTP_200_OK,
    summary="开始后处理",
    description="Agent触发开始后处理任务",
    tags=["后处理"]
)
async def start_post_process(request: PostProcessStartRequest) -> StandardResponse:
    """
    开始后处理接口

    参数:
    - **episodeId**: 剧集ID
    - **localPath**: 本地原始数据路径
    - **checkPath**: 后处理后check存放的本地路径
    - **algorithmPath**: 后处理后Algorithm存放的本地路径
    - **videoQuality**: 视频质量 (1:无损, 2:超清, 3:高清, 4:流畅)
    """
    try:
        # 调用服务层开始后处理, 异步执行，不需要等待返回结果
        asyncio.create_task(
            post_process_service.start_post_process(
                episode_id=request.episodeId,
                local_path=request.localPaths,
                cloud_path=request.cloudPaths,
                video_quality=request.videoQuality
            )
        )

        return StandardResponse(
            code=0,
            data={
            }
        )

    except PostProcessException as e:
        # 处理已知的业务异常
        return StandardResponse(
            code=e.status_code,
            message=str(e.detail),
            data={}
        )
    except Exception as e:
        # 处理未知异常
        return StandardResponse(
            code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            message=f"内部服务器错误: {str(e)}",
            data={}
        )


@router.post(
    "/post_process_stop",
    response_model=StandardResponse,
    status_code=status.HTTP_200_OK,
    summary="结束后处理",
    description="Agent触发结束后处理任务",
    tags=["后处理"]
)
async def stop_post_process(request: PostProcessStopRequest) -> StandardResponse:
    """
    结束后处理接口

    参数:
    - **episodeId**: 剧集ID
    """
    try:
        # 调用服务层停止后处理
        task_status = await post_process_service.stop_post_process(request.episodeId)

        return StandardResponse(
            code=0,
            message=f"后处理任务 {request.episodeId} 已停止",
            data={
                "episodeId": task_status.episode_id,
                "status": task_status.status,
                "endTime": task_status.end_time
            }
        )

    except PostProcessException as e:
        # 处理已知的业务异常
        return StandardResponse(
            code=e.status_code,
            message=str(e.detail),
            data={}
        )
    except Exception as e:
        # 处理未知异常
        return StandardResponse(
            code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            message=f"内部服务器错误: {str(e)}",
            data={}
        )


@router.get(
    "/task/{episode_id}/status",
    response_model=StandardResponse,
    status_code=status.HTTP_200_OK,
    summary="获取任务状态",
    description="获取指定剧集的后处理任务状态",
    tags=["后处理"]
)
async def get_task_status(episode_id: int) -> StandardResponse:
    """
    获取任务状态接口

    参数:
    - **episode_id**: 剧集ID (路径参数)
    """
    try:
        task_status = await post_process_service.get_task_status(episode_id)

        if not task_status:
            return StandardResponse(
                code=status.HTTP_404_NOT_FOUND,
                message=f"任务 {episode_id} 不存在",
                data={}
            )

        return StandardResponse(
            code=0,
            message="获取任务状态成功",
            data=task_status.dict()
        )

    except Exception as e:
        return StandardResponse(
            code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            message=f"内部服务器错误: {str(e)}",
            data={}
        )


@router.get(
    "/tasks",
    response_model=StandardResponse,
    status_code=status.HTTP_200_OK,
    summary="获取所有任务",
    description="获取所有后处理任务的状态",
    tags=["后处理"]
)
async def get_all_tasks() -> StandardResponse:
    """
    获取所有任务接口
    """
    try:
        # 这里可以添加分页、过滤等逻辑
        tasks = []
        for task in post_process_service.tasks.values():
            tasks.append(task.dict())

        return StandardResponse(
            code=0,
            message="获取任务列表成功",
            data={"tasks": tasks, "total": len(tasks)}
        )

    except Exception as e:
        return StandardResponse(
            code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            message=f"内部服务器错误: {str(e)}",
            data={}
        )