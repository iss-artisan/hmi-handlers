#!/bin/bash

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# 检查虚拟环境
if [ ! -d "$SCRIPT_DIR/venv" ]; then
    echo "[ERROR] 找不到虚拟环境目录 venv"
    exit 1
fi

# 检查并解压语音包
VOICE_DIR="/data/hmi/hmi-status"
VOICE_ZIP="$SCRIPT_DIR/app/BroadcastAudio.zip"
REQUIRED_FILES=(
    "normal_operation.wav"
    "motor_abnormal.wav"
    "task_complete_success.wav"
    "task_complete_failed.wav"
    "battery_low.wav"
    "connection_abnormal.wav"
    "countdown_5.wav"
    "countdown_4.wav"
    "countdown_3.wav"
    "countdown_2.wav"
    "countdown_1.wav"
)

# 检查语音包是否完整
VOICE_MISSING=0
for voice_file in "${REQUIRED_FILES[@]}"; do
    if [ ! -f "$VOICE_DIR/$voice_file" ]; then
        VOICE_MISSING=1
        break
    fi
done

if [ $VOICE_MISSING -eq 1 ]; then
    echo "[INFO] 语音包不完整或不存在，正在解压..."
    if [ ! -f "$VOICE_ZIP" ]; then
        echo "[ERROR] 找不到语音包文件: $VOICE_ZIP"
        exit 1
    fi
    mkdir -p "$VOICE_DIR"
    unzip -o "$VOICE_ZIP" -d "$VOICE_DIR"

    # 再次检查
    for voice_file in "${REQUIRED_FILES[@]}"; do
        if [ ! -f "$VOICE_DIR/$voice_file" ]; then
            echo "[ERROR] 解压后仍缺少语音文件: $voice_file"
            exit 1
        fi
    done
    echo "[INFO] 语音包解压成功"
fi

# 设置环境变量
export PATH="$SCRIPT_DIR/venv/bin:$PATH"
export PYTHONPATH="$SCRIPT_DIR/app:$PYTHONPATH"

# 进入应用目录
cd "$SCRIPT_DIR/app"

# 启动服务
echo "[INFO] 正在启动 HMI Broadcast Service..."
echo "[INFO] 配置文件: $SCRIPT_DIR/app/config/config.yaml"
exec python3 src/main.pyc
