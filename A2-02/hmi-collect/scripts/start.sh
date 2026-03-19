#!/bin/bash
#
# collector-handler (hmi-collect) 启动脚本
#
# 约定目录结构（打包输出或安装目录）：
#   <ROOT>/
#     ├── venv/
#     └── app/
#           ├── src/main.pyc
#           └── config/config.yaml
#
# 用法：
#   - 在打包/安装后的目录中执行：./start.sh
#
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# 检查虚拟环境
if [ ! -d "$SCRIPT_DIR/venv" ]; then
  echo "[ERROR] 找不到虚拟环境目录 venv（期望路径：$SCRIPT_DIR/venv）"
  exit 1
fi

# 设置环境变量
export PATH="$SCRIPT_DIR/venv/bin:$PATH"
export PYTHONPATH="$SCRIPT_DIR/app:$PYTHONPATH"

# 如需加载 ROS 2 环境，在此处根据实际情况启用
if [ -f "/home/ros/setup.sh" ]; then
  # shellcheck disable=SC1091
  source /home/ros/setup.sh
  echo "[INFO] ROS 2 环境已加载"
fi

# 确保日志目录存在（与 config/config.yaml 默认 logging.dir 保持一致）
LOG_DIR="/data/hmi/logs"
mkdir -p "$LOG_DIR"

cd "$SCRIPT_DIR/app"

echo "[INFO] 正在启动 collector-handler..."
echo "[INFO] 配置文件: $SCRIPT_DIR/app/config/config.yaml"
echo "[INFO] 日志目录: $LOG_DIR"

exec python3 src/main.pyc

