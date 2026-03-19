# import time
# from prefect import get_run_logger
#
# def sync_log_execution_time(func):
#     def wrapper(*args, **kwargs):
#         if 'logger' in kwargs:
#             logger = kwargs['logger']
#         else:
#             logger = get_run_logger()
#
#         function_name = func.__name__
#         logger.warning(f"{function_name} start")
#         start_time = time.time()
#
#         try:
#             result = func(*args, **kwargs)
#         finally:
#             end_time = time.time()
#             logger.warning(f"{function_name} finished in {end_time - start_time:.2f}s")
#
#         return result
#
#     return wrapper
#
# def async_log_execution_time(func):
#     async def wrapper(*args, **kwargs):
#         if 'logger' in kwargs:
#             logger = kwargs['logger']
#         else:
#             logger = get_run_logger()
#
#         function_name = func.__name__
#         logger.warning(f"{function_name} start")
#         start_time = time.time()
#
#         try:
#             result = await func(*args, **kwargs)
#         finally:
#             end_time = time.time()
#             logger.warning(f"{function_name} finished in {end_time - start_time:.2f}s")
#
#         return result
#
#     return wrapper