#!/bin/bash

# 定义构建目录
BUILD_DIR="build"

# 构建类型：默认使用 Release，可通过第一个参数指定为 Debug
BUILD_TYPE="${1:-Release}"

# 检查构建目录是否存在，如果不存在则创建
if [ ! -d "$BUILD_DIR" ]; then
    echo "构建目录 $BUILD_DIR 不存在，正在创建..."
    mkdir "$BUILD_DIR" || {
        echo "创建构建目录失败"
        exit 1
    }
fi

# 进入构建目录
cd "$BUILD_DIR" || {
    echo "无法进入目录 $BUILD_DIR"
    exit 1
}

# 清理构建目录
echo "清理构建目录..."
rm -rf * || {
    echo "清理构建目录失败"
    exit 1
}

# 执行 CMake 配置
echo "执行 CMake 配置，构建类型: ${BUILD_TYPE}..."
cmake -DCMAKE_BUILD_TYPE="${BUILD_TYPE}" .. || {
    echo "CMake 配置失败"
    exit 1
}

# 执行构建
echo "执行构建..."
make || {
    echo "构建失败"
    exit 1
}
