#!/bin/bash

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# 检查虚拟环境
if [ ! -d "$SCRIPT_DIR/venv" ]; then
    echo "[ERROR] 找不到虚拟环境目录 venv"
    exit 1
fi

# 设置环境变量
export PATH="$SCRIPT_DIR/venv/bin:$PATH"
export PYTHONPATH="$SCRIPT_DIR/app:$PYTHONPATH"

# 加载 ROS 2 环境
if [ -f "/home/ros/setup_env.sh" ]; then
    source /home/ros/setup_env.sh
    echo "[INFO] ROS 2 环境已加载"
fi

# 确保日志目录存在
LOG_DIR="/data/hmi/logs"
mkdir -p "$LOG_DIR"

# 进入应用目录
cd "$SCRIPT_DIR/app"

# 启动服务
echo "[INFO] 正在启动 HMI Status Handler..."
echo "[INFO] 配置文件：$SCRIPT_DIR/app/.env"
echo "[INFO] 日志目录：$LOG_DIR"
exec python3 src/main.pyc
