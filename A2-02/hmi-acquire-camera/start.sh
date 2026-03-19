#!/bin/bash

# 获取脚本所在目录
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

# 定义目标目录
TARGET_DIR="/data/hmi/hmi-acquire-camera/"

# 定义源目录（安装包 config 目录）
SOURCE_DIR="$(dirname "$0")/config"

# 检查目标目录是否存在，不存在则创建
if [ ! -d "$TARGET_DIR" ]; then
    echo "创建目标目录：$TARGET_DIR"
    mkdir -p "$TARGET_DIR"
fi

# 检查源目录是否存在
if [ ! -d "$SOURCE_DIR" ]; then
    echo "错误：源目录 $SOURCE_DIR 不存在"
    exit 1
fi

# 复制 config 目录下的所有文件到目标目录（不覆盖已存在的文件）
echo "正在复制配置文件..."
cp -n "$SOURCE_DIR"/* "$TARGET_DIR/"

# 创建日志目录
LOG_DIR="/data/hmi/logs"
mkdir -p "${LOG_DIR}"

# 设置目标目录下所有文件的权限为 777
echo "正在设置文件权限为 777..."
chmod 777 -R /data/hmi/hmi-acquire-camera/

# 加载 ROS/运行环境（提供 LD_LIBRARY_PATH 等）
if [ -f "/home/ros/setup_env.sh" ]; then
    # shellcheck disable=SC1091
    source /home/ros/setup_env.sh
else
    echo "错误：环境脚本 /home/ros/setup_env.sh 不存在"
    exit 1
fi

ulimit -c unlimited 

# 配置 AddressSanitizer，将崩溃信息写入日志文件
export ASAN_OPTIONS="new_delete_type_mismatch=0:log_path=${LOG_DIR}/asan:abort_on_error=1:halt_on_error=1:detect_leaks=0"

# 进入 build 目录
cd "$SCRIPT_DIR/build"
# 运行二进制，并将标准输出/错误重定向到日志文件
exec ./hmi-acquire-camera

