from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class PreprocessContext:
    episode_id: int
    local_path: str
    begin_time_ms: Optional[int]
    end_time_ms: Optional[int]
    countdown_end_time_ms: Optional[int]
    task_id: Optional[int]
    job_id: Optional[int]
    text: Optional[str]
