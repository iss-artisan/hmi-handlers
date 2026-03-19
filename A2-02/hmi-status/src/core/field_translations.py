"""字段名和错误类型中文翻译"""

# 字段名中文映射
FIELD_NAME_MAP = {
    # 通用
    "header": "请求头",
    "body": "请求体",
    "query": "查询参数",
    "path": "路径参数",
    "form": "表单数据",
    # 认证
    "authorization": "Authorization",
    "token": "令牌",
    # 机器人相关
    "joint_name": "关节名称",
    "jointName": "关节名称",
    "position": "位置",
    "temperature": "温度",
    "error_code": "错误码",
    "errorCode": "错误码",
    "control": "控制项",
    "name": "名称",
    "value": "值",
    # 电池相关
    "state": "状态",
    "capacity": "电量",
    "battery": "电池",
    # VR 相关
    "vr_device": "VR 设备",
    "vrDevice": "VR 设备",
    # 故障相关
    "fault_info": "故障信息",
    "faultInfo": "故障信息",
    "fault_title": "故障标题",
    "faultLevel": "故障级别",
    "fault_code": "故障代码",
    # 机器人信息
    "robot_info": "机器人信息",
    "robotInfo": "机器人信息",
    "version_list": "版本列表",
    "versionList": "版本列表",
    "camera_info": "相机信息",
    "cameraInfo": "相机信息",
    "machine_type": "机型",
    "end_effector_type": "末端执行器类型",
    "aid": "机器人序列号",
    # 健康检查
    "handler_name": "处理器名称",
    "port": "端口",
    "base_url": "基础 URL",
    "modules": "模块",
}

# 错误类型中文映射
ERROR_TYPE_MAP = {
    # 通用
    "missing": "缺少",
    "field required": "必填字段",
    "value_error.missing": "缺少必填字段",
    # 类型错误
    "type_error.integer": "必须是整数",
    "type_error.int": "必须是整数",
    "type_error.str": "必须是字符串",
    "type_error.bool": "必须是布尔值",
    "type_error.list": "必须是列表",
    "type_error.dict": "必须是字典",
    # Pydantic v2 类型错误
    "int_parsing": "无法解析为整数",
    "invalid": "无效的",
    "Input should be a valid integer": "必须是整数",
    "unable to parse string as an integer": "无法将字符串解析为整数",
    "is not a valid integer": "不是有效的整数",
    "json_invalid": "JSON 格式错误",
    "JSON decode error": "JSON 格式错误",
    "json.decoder.JSONDecodeError": "JSON 格式错误",
    # 数值验证
    "value_error.number.not_gt": "必须大于",
    "value_error.number.not_ge": "必须大于等于",
    "value_error.number.not_lt": "必须小于",
    "value_error.number.not_le": "必须小于等于",
    "value_error.number.multiple_of": "必须是倍数",
    # 字符串验证
    "value_error.str.min_length": "长度不能小于",
    "value_error.str.max_length": "长度不能大于",
    "value_error.str.email": "邮箱格式不正确",
    "value_error.str.regex": "格式不正确",
    # 其他
    "value_error.url": "URL 格式不正确",
    "value_error.uuid": "UUID 格式不正确",
    "value_error.date": "日期格式不正确",
    "value_error.datetime": "日期时间格式不正确",
}
