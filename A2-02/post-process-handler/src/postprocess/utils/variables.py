import os
from postprocess.utils.consts import PrefectContextVariable

class VariableWrapper:
    def __init__(self, initial_value):
        self.value = initial_value

# 创建一个可变对象来包装变量
idx_tp_variable = VariableWrapper(os.environ.get(
    PrefectContextVariable.IDX_TP.value,
    ''
))

view_config_variable = VariableWrapper(os.environ.get(
    PrefectContextVariable.VIEW_CONFIG.value,
    ''
))
