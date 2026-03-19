
import aiohttp

from postprocess.core.config import settings
from postprocess.utils.log_util import Log

logger = Log.get_logger(__name__)

async def report_task_result(episode_id: int, status: int = None, error_code: int = None,error_message: str = None) -> bool:
    """
    向后端服务上报任务处理结果。
    （此方法无变化）
    """

    payload = {
        "episodeId": episode_id,
        "statusInfo": {
            "collectStatus": status,
        },
        "errorCode": error_code,
        "errorMsg": error_message,
    }
    try:
        url = settings.AGENT_URL + "/" + settings.AGENT_REPORT_URI
        async with aiohttp.ClientSession().put(url, json=payload, timeout=settings.AGENT_TIMEOUT_SECONDS) as resp:
            text = await resp.text()
            logger.debug(f"Raw response: {text[:500]}")
            if resp.status != 200:
                logger.error(f"HTTP error {resp.status}, response: {text}")
                resp.raise_for_status()
                return False
            try:
                data = await resp.json()
            except Exception as json_err:
                logger.error(f"Failed to parse JSON response: {text[:200]}")
                raise json_err
            logger.debug(f"Parsed response data: {data}")
            if data.get("code") == 0:
                return True
            else:
                logger.error(f"Report result failed with response: {data}")
                return False
    except Exception as e:
        logger.exception(f"Failed to report task result: {e}")
        return False

async def report_capabilities() -> bool:
    """
    向后端服务上报任务处理结果。
    （此方法无变化）
    """

    payload = {
        "handlerName": settings.APP_NAME,
        "host": settings.HOST,
        "port": settings.PORT,
        "baseUrl": settings.API_V2_PREFIX,
        "modules": {
            "postProcess": {
                "support": True,
                "config": [],
            }
        }
    }
    try:
        url = settings.AGENT_URL + "/" + settings.AGENT_CAPABILITIES_URI
        async with aiohttp.ClientSession().post(url, json=payload, timeout=settings.AGENT_TIMEOUT_SECONDS) as resp:
            text = await resp.text()
            logger.debug(f"Raw response: {text[:500]}")
            if resp.status != 200:
                logger.error(f"HTTP error {resp.status}, response: {text}")
                resp.raise_for_status()
                return False
            try:
                data = await resp.json()
            except Exception as json_err:
                logger.error(f"Failed to parse JSON response: {json_err}")
                return  False
            logger.debug(f"Parsed response data: {data}")
            if data.get("code") == 0:
                return True
            else:
                logger.error(f"Report result failed with response: {data}")
                return False
    except Exception as e:
        logger.exception(f"Failed to report task result: {e}")
        return False


