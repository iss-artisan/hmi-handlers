from __future__ import annotations

MAIN_MODULE = 0x7
SUB_MODULE = 0x1


def build_code(errcode: int) -> int:
    """
    统一错误码：UINT32
    Code = (mainMoudle << 24) | (subMoudle << 20) | (errcode)
    - mainMoudle 固定 0x7
    - subMoudle 固定 0x1
    - errcode 由业务自行分配（建议 0~0xFFFFF）
    """
    return (MAIN_MODULE << 24) | (SUB_MODULE << 20) | (errcode & 0xFFFFF)

