#!/usr/bin/env bash
set -euo pipefail

# 调用 scripts/build.sh 脚本进行打包，并将最终产物以版本号命名放入 dist/。
# 版本号规则：优先使用“当前提交的 tag（exact match）”，否则使用当前分支名。
#
# 输出：
# - dist/hmi-acquire-mcap-<version>.tar            (仅保留一个 tar 包)
#
# 同时清理 scripts/build.sh 产生的中间产物：
# - package-output/hmi-acquire-mcap/
# - package-output/hmi-acquire-mcap.tar.gz

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SCRIPTS_DIR="$PROJECT_DIR/scripts"

DIST_DIR="$PROJECT_DIR/dist"
BUILD_ROOT="$PROJECT_DIR/package-output"
BUILD_OUTPUT_DIR="$BUILD_ROOT/hmi-acquire-mcap"
BUILD_ARCHIVE_TGZ="$BUILD_ROOT/hmi-acquire-mcap.tar.gz"

log_info() { echo "[INFO] $1"; }
log_success() { echo "[SUCCESS] $1"; }
log_error() { echo "[ERROR] $1" >&2; }

require_cmd() {
    if ! command -v "$1" >/dev/null 2>&1; then
        log_error "未找到命令：$1"
        exit 1
    fi
}

get_version() {
    # 获取当前代码的分支名称或者 tag 名称（tag 优先）
    local version=""

    if version="$(git -C "$PROJECT_DIR" describe --tags --exact-match 2>/dev/null)"; then
        printf '%s' "$version"
        return 0
    fi

    version="$(git -C "$PROJECT_DIR" rev-parse --abbrev-ref HEAD 2>/dev/null || true)"
    if [ -z "$version" ] || [ "$version" = "HEAD" ]; then
        # 兜底：脱离分支（detached HEAD）时用短 hash
        version="$(git -C "$PROJECT_DIR" rev-parse --short HEAD 2>/dev/null || true)"
    fi

    if [ -z "$version" ]; then
        log_error "无法获取版本号（tag/branch/hash）"
        exit 1
    fi

    # 文件名安全化：将不适合作为路径的字符替换成 '-'
    version="${version//\//-}"
    version="${version// /-}"
    version="${version//:/-}"
    version="${version//@/-}"

    printf '%s' "$version"
}

main() {
    require_cmd git
    require_cmd tar

    if [ ! -x "$SCRIPTS_DIR/build.sh" ]; then
        log_error "未找到可执行的构建脚本：$SCRIPTS_DIR/build.sh"
        exit 1
    fi

    local version
    version="$(get_version)"

    local versioned_name="hmi-acquire-mcap-$version"
    local dist_output_dir="$DIST_DIR/$versioned_name"
    local dist_tar_path="$DIST_DIR/$versioned_name.tar"

    log_info "项目目录：$PROJECT_DIR"
    log_info "版本号：$version"

    mkdir -p "$DIST_DIR"

    # 清理 dist 旧产物（避免混淆）
    rm -rf "$dist_output_dir"
    rm -f "$dist_tar_path"

    log_info "开始执行构建脚本..."
    bash "$SCRIPTS_DIR/build.sh" "$BUILD_OUTPUT_DIR"

    if [ ! -d "$BUILD_OUTPUT_DIR" ]; then
        log_error "构建失败：未生成目录 $BUILD_OUTPUT_DIR"
        exit 1
    fi

    log_info "移动产物到 dist 并按版本重命名..."
    mv "$BUILD_OUTPUT_DIR" "$dist_output_dir"

    log_info "生成 tar 包：$dist_tar_path"
    tar -cf "$dist_tar_path" -C "$DIST_DIR" "$versioned_name"

    log_info "删除 dist 下的目录，仅保留压缩包..."
    rm -rf "$dist_output_dir"

    log_info "删除 build.sh 中间产物与 package-output 目录..."
    rm -f "$BUILD_ARCHIVE_TGZ" 2>/dev/null || true
    rm -rf "$BUILD_ROOT" 2>/dev/null || true

    log_success "打包完成"
    log_success "压缩包：$dist_tar_path"
}

main "$@"