#!/bin/bash
#
# HMI Post-process Handler 发布打包脚本（位于 scripts/）
#
# 功能：
#   1) 调用 build.sh 构建打包目录
#   2) 生成版本号 version（优先级：分支名 > tag > 短 SHA）
#   3) 将构建产物复制到 dist/ 下并重命名为 hmi-post-process-<version>
#   4) 打成 tar 包：dist/hmi-post-process-<version>.tar
#   5) 清理中间产物（临时构建目录 + dist 下的未压缩目录）
#
# 用法：
#   ./scripts/package.sh
#

set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DIST_DIR="$PROJECT_DIR/dist"

# ---------------------------------------------------------------------------
# log_info
# 说明：标准化输出信息级别日志
# 参数：
#   $1 - 要输出的消息文本
# 返回：无
# ---------------------------------------------------------------------------
log_info() {
    echo "[INFO] $1"
}

# ---------------------------------------------------------------------------
# log_warn
# 说明：标准化输出告警级别日志
# 参数：
#   $1 - 要输出的消息文本
# 返回：无
# ---------------------------------------------------------------------------
log_warn() {
    echo "[WARN] $1"
}

# ---------------------------------------------------------------------------
# log_error
# 说明：标准化输出错误级别日志（输出到 stderr）
# 参数：
#   $1 - 要输出的消息文本
# 返回：无
# ---------------------------------------------------------------------------
log_error() {
    echo "[ERROR] $1" >&2
}

# ---------------------------------------------------------------------------
# get_version
# 说明：根据当前 git 状态推导版本号
#       优先使用分支名（非 HEAD），其次 exact-match 的 tag，最后短 SHA
# 参数：无（使用当前仓库）
# 返回：echo 出版本号字符串；失败时返回非 0
# ---------------------------------------------------------------------------
get_version() {
    cd "$PROJECT_DIR"

    local branch_name=""
    branch_name="$(git rev-parse --abbrev-ref HEAD 2>/dev/null || true)"
    if [ -n "$branch_name" ] && [ "$branch_name" != "HEAD" ]; then
        echo "$branch_name"
        return 0
    fi

    local exact_tag=""
    exact_tag="$(git describe --tags --exact-match 2>/dev/null || true)"
    if [ -n "$exact_tag" ]; then
        echo "$exact_tag"
        return 0
    fi

    local short_sha=""
    short_sha="$(git rev-parse --short HEAD 2>/dev/null || true)"
    if [ -n "$short_sha" ]; then
        echo "$short_sha"
        return 0
    fi

    log_error "无法从 git 获取 version（请确认当前目录是 git 仓库且存在提交）"
    return 1
}

# ---------------------------------------------------------------------------
# main
# 说明：发布打包主流程
# 步骤：
#   1) 校验依赖（git）
#   2) 计算版本号并准备 dist 目录
#   3) 调用 build.sh 将产物输出到临时目录
#   4) 将产物复制为 dist/hmi-post-process-<version>
#   5) 生成 dist/hmi-post-process-<version>.tar
#   6) 清理临时与未压缩目录
# 参数：
#   透传给脚本的参数（当前未使用）
# 返回：0 表示成功，非 0 表示失败
# ---------------------------------------------------------------------------
main() {
    cd "$PROJECT_DIR"

    if ! command -v git >/dev/null 2>&1; then
        log_error "未找到 git，请先安装 git"
        exit 1
    fi

    local version=""
    version="$(get_version)"
    log_info "版本号: $version"

    mkdir -p "$DIST_DIR"

    local package_name="hmi-post-process-$version"
    local temp_build_root=""
    temp_build_root="$(mktemp -d -t hmi-post-process-build-XXXXXXXX)"

    local temp_build_output_dir="$temp_build_root/hmi-post-process"
    local dist_package_dir="$DIST_DIR/$package_name"
    local dist_tar_path="$DIST_DIR/$package_name.tar"

    if [ -e "$dist_tar_path" ]; then
        log_warn "发现已存在的包，将覆盖: $dist_tar_path"
        rm -f "$dist_tar_path"
    fi

    if [ -d "$dist_package_dir" ]; then
        log_warn "发现已存在的目录，将覆盖: $dist_package_dir"
        rm -rf "$dist_package_dir"
    fi

    log_info "开始执行构建（输出到临时目录）..."
    "$PROJECT_DIR/scripts/build.sh" "$temp_build_output_dir"

    if [ ! -d "$temp_build_output_dir" ]; then
        log_error "构建失败：未生成输出目录 $temp_build_output_dir"
        exit 1
    fi

    log_info "复制构建产物到 dist/: $dist_package_dir"
    cp -a "$temp_build_output_dir" "$dist_package_dir"

    log_info "生成 tar 包: $dist_tar_path"
    tar -cf "$dist_tar_path" -C "$DIST_DIR" "$package_name"

    log_info "清理中间产物..."
    rm -rf "$temp_build_root"
    rm -rf "$dist_package_dir"

    log_info "打包完成: $dist_tar_path"
    if command -v du >/dev/null 2>&1; then
        log_info "包大小: $(du -sh "$dist_tar_path" | awk '{print $1}')"
    fi
}

main "$@"