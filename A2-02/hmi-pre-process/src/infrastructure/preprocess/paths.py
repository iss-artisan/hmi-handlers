from __future__ import annotations

from pathlib import Path

CONFIG_DIR = Path(__file__).resolve().parents[3] / "config"
CAMERA_JSON_FILE = CONFIG_DIR / "camera.json"
FILE_INTEGRITY_TEMPLATE = CONFIG_DIR / "file-integrity.json"
JOINT_NAMES_PATH = CONFIG_DIR / "joint_name.json"
JOINT_MAPPING_PATH = CONFIG_DIR / "joint_mapping.json"
