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
    # 语音播报
    "id": "请求ID",
    "reportType": "播报类型",
    "statusFlag": "状态标志",
    "numericData": "数值数据",
    "microphone": "麦克风",
    "status": "状态",
    "volume": "音量",
    "text": "播报文本",
    "audio_path": "音频路径",
    "tts_type": "语音合成类型",
    "language": "语言",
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
    "json_invalid": "JSON格式错误",
    "JSON decode error": "JSON格式错误",
    "json.decoder.JSONDecodeError": "JSON格式错误",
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
    "value_error.url": "URL格式不正确",
    "value_error.uuid": "UUID格式不正确",
    "value_error.date": "日期格式不正确",
    "value_error.datetime": "日期时间格式不正确",
}
