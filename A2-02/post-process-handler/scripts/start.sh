#!/bin/bash
#
# HMI Post-process Handler 启动脚本
# 用于在打包目录中启动 FastAPI 服务
#
# 使用方式（在打包后的目录中）:
#   cd /path/to/hmi-post-process
#   ./start.sh

set -e

BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="$BASE_DIR/venv"
APP_DIR="$BASE_DIR/app"

log_info() {
    echo "[INFO] $1"
}

log_error() {
    echo "[ERROR] $1" >&2
}

if [ ! -d "$VENV_DIR" ]; then
    log_error "未找到虚拟环境目录: $VENV_DIR，请先执行 scripts/build.sh 进行打包"
    exit 1
fi

if [ ! -d "$APP_DIR" ]; then
    log_error "未找到应用目录: $APP_DIR，请检查打包结果"
    exit 1
fi

# 激活虚拟环境
log_info "激活虚拟环境: $VENV_DIR"
# shellcheck disable=SC1090
source "$VENV_DIR/bin/activate"

# 切换到应用目录，并把 src 加到 PYTHONPATH，保证能找到 postprocess 包
cd "$APP_DIR"
export PYTHONPATH="$APP_DIR/src:${PYTHONPATH:-}"

log_info "启动 Post-process Handler 服务..."

# 强制使用打包目录的虚拟环境解释器，避免 PATH 指向系统 python3 导致缺包
VENV_PY="$VENV_DIR/bin/python"
if [ ! -x "$VENV_PY" ]; then
    log_error "未找到虚拟环境解释器: $VENV_PY"
    exit 1
fi

log_info "当前 Python: $("$VENV_PY" -c 'import sys; print(sys.executable)')"

# 直接运行入口（FastAPI 服务）
exec "$VENV_PY" -m postprocess.main

