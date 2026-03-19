#!/bin/bash
#
# HMI Broadcast Service 发布打包脚本
#
# 目标：
# - 先调用 scripts/build.sh 生成可部署目录
# - 将产物放入 dist/hmi-audio-<version>/
#   其中 <version> 优先取当前 tag（若 HEAD 正好在 tag 上），否则取当前分支名；若为 detached HEAD，则用短 commit id
# - 压缩为 dist/hmi-audio-<version>.tar（不加 gzip）
# - 删除中间产物（目录）与构建过程中产生的临时文件（requirements-runtime.txt）
#
# 使用方法：
#   ./scripts/package.sh
#   - 会直接触发 ./scripts/build.sh
#   - 再将 build 产物压缩为 dist/hmi-audio-<version>.tar
#

set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DIST_DIR="$PROJECT_DIR/dist"
TMP_OUT=""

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
  # 优先：若当前 commit 正好打了 tag，直接用 tag 名
  local tag=""
  tag="$(git -C "$PROJECT_DIR" describe --tags --exact-match 2>/dev/null || true)"
  if [[ -n "$tag" ]]; then
    echo "$tag"
    return 0
  fi

  # 其次：分支名（若为 detached HEAD，则返回 HEAD）
  local branch=""
  branch="$(git -C "$PROJECT_DIR" rev-parse --abbrev-ref HEAD 2>/dev/null || true)"
  if [[ -n "$branch" && "$branch" != "HEAD" ]]; then
    echo "$branch"
    return 0
  fi

  # 最后：短 commit id
  git -C "$PROJECT_DIR" rev-parse --short HEAD
}

sanitize_version() {
  # 目录/文件名安全：把可能出现的 '/' 等替换掉
  local v="$1"
  v="${v//\//-}"
  v="${v// /-}"
  echo "$v"
}

main() {
  require_cmd git
  require_cmd tar
  require_cmd mktemp

  mkdir -p "$DIST_DIR"

  local version raw_version
  raw_version="$(get_version)"
  version="$(sanitize_version "$raw_version")"

  local package_dir_name="hmi-audio-$version"
  local tar_path="$DIST_DIR/${package_dir_name}.tar"

  log_info "当前版本标识: $raw_version -> $version"

  cleanup() {
    if [[ -n "${TMP_OUT:-}" ]]; then
      rm -rf "$TMP_OUT" >/dev/null 2>&1 || true
    fi
  }
  trap cleanup EXIT

  # 使用临时输出目录进行构建，避免产生中间产物目录残留
  TMP_OUT="$(mktemp -d -t hmi-audio-build-XXXXXX)"
  local source_dir="$TMP_OUT/hmi-audio"
  log_info "开始调用 build.sh 构建..."
  "$PROJECT_DIR/scripts/build.sh" "$source_dir"

  # 目标目录：dist/hmi-audio-<version>/
  local final_dir="$DIST_DIR/$package_dir_name"
  rm -rf "$final_dir"
  mv "$source_dir" "$final_dir"

  # 生成 tar 包（不压缩）
  rm -f "$tar_path"
  log_info "开始生成 tar 包: $tar_path"
  tar -C "$DIST_DIR" -cf "$tar_path" "$package_dir_name"
  log_success "tar 包生成完成: $tar_path"

  # 删除中间产物目录，仅保留 .tar
  rm -rf "$final_dir"

  # 删除 build.sh 导出的运行时依赖清单（视为临时产物）
  if [[ -f "$PROJECT_DIR/requirements-runtime.txt" ]]; then
    rm -f "$PROJECT_DIR/requirements-runtime.txt"
  fi

  log_success "打包完成（已清理中间产物）。输出文件: $tar_path"
}

main "$@"

