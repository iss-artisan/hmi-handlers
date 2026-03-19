#!/bin/bash
#
# HMI Status Handler 发版打包脚本
#
# 功能：
# - 调用 build.sh 生成可分发目录（包含 venv + app + start.sh 等）
# - 自动计算版本号（优先 tag，其次分支名，再兜底 pyproject.toml version）
# - 将产物整理到 dist/hmi-status-<version>，并打包为 dist/hmi-status-<version>.tar
# - 清理中间产物，只保留最终 .tar
#
# 使用方法：
#   ./scripts/package.sh
#
# 输出：
#   dist/hmi-status-<version>.tar
#

set -euo pipefail

# ============================================================================
# 日志函数
# ============================================================================

# 输出普通信息日志
log_info() {
  echo "[INFO] $1"
}

# 输出成功信息日志
log_success() {
  echo "[SUCCESS] $1"
}

# 输出警告信息日志
log_warn() {
  echo "[WARN] $1"
}

# 输出错误信息日志（到 stderr）
log_error() {
  echo "[ERROR] $1" >&2
}

# ============================================================================
# 路径/常量
# ============================================================================

# 计算项目根目录（A2-02/hmi-status）
get_project_dir() {
  cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd
}

# 返回 dist 目录路径
get_dist_dir() {
  local project_dir="$1"
  echo "$project_dir/dist"
}

# 返回 build.sh 默认输出目录（与 build.sh 保持一致）
get_build_output_dir() {
  local project_dir="$1"
  echo "$project_dir/hmi-status"
}

# ============================================================================
# 版本号计算
# ============================================================================

# 获取当前 git tag（若 HEAD 有 tag，返回 tag；否则返回空）
get_git_tag() {
  local project_dir="$1"
  (cd "$project_dir" && git describe --tags --exact-match 2>/dev/null) || true
}

# 获取当前 git 分支名（detached HEAD 时返回空）
get_git_branch() {
  local project_dir="$1"
  local branch
  branch="$(cd "$project_dir" && git rev-parse --abbrev-ref HEAD 2>/dev/null || true)"
  if [[ "$branch" == "HEAD" ]]; then
    echo ""
  else
    echo "$branch"
  fi
}

# 规范化版本字符串：把不适合文件名的字符替换为 '-'
sanitize_version() {
  local raw="$1"
  # 允许：字母/数字/点/下划线/短横线；其它替换为 '-'
  echo "$raw" | sed -E 's/[^A-Za-z0-9._-]+/-/g'
}

# 综合计算版本号：tag > branch
resolve_version() {
  local project_dir="$1"

  local tag branch ver
  tag="$(get_git_tag "$project_dir")"
  if [[ -n "${tag:-}" ]]; then
    ver="$tag"
  else
    branch="$(get_git_branch "$project_dir")"
    if [[ -n "${branch:-}" ]]; then
      ver="$branch"
    else
      log_error "无法确定版本：当前 HEAD 没有 tag，且处于 detached HEAD（没有分支名）"
      log_error "请切换到某个分支或为当前提交打 tag 后再执行打包"
      exit 1
    fi
  fi

  sanitize_version "$ver"
}

# ============================================================================
# 打包流程
# ============================================================================

# 确保依赖存在：git、tar、bash
check_dependencies() {
  if ! command -v git >/dev/null 2>&1; then
    log_error "未找到 git，请先安装 git"
    exit 1
  fi
  if ! command -v tar >/dev/null 2>&1; then
    log_error "未找到 tar，请先安装 tar"
    exit 1
  fi
}

# 清理并创建 dist 目录
prepare_dist_dir() {
  local dist_dir="$1"
  mkdir -p "$dist_dir"
}

# 执行 build.sh 生成临时构建目录
run_build() {
  local project_dir="$1"
  local build_output_dir="$2"

  log_info "执行构建脚本：scripts/build.sh"
  (cd "$project_dir" && bash "$project_dir/scripts/build.sh" "$build_output_dir")
  log_success "构建完成：$build_output_dir"
}

# 将构建产物移动到 dist/hmi-status-<version>
stage_artifacts() {
  local build_output_dir="$1"
  local staged_dir="$2"

  if [[ ! -d "$build_output_dir" ]]; then
    log_error "构建输出目录不存在：$build_output_dir"
    exit 1
  fi

  rm -rf "$staged_dir"
  mv "$build_output_dir" "$staged_dir"
  log_success "产物已整理到：$staged_dir"
}

# 将 dist/hmi-status-<version> 打包为 dist/hmi-status-<version>.tar
create_tarball() {
  local dist_dir="$1"
  local staged_basename="$2"
  local tar_path="$3"

  (cd "$dist_dir" && tar -cf "$tar_path" "$staged_basename")
  log_success "已生成 tar 包：$tar_path"
}

# 清理中间目录，只保留 tar 包
cleanup_intermediate() {
  local staged_dir="$1"
  rm -rf "$staged_dir"
}

# ============================================================================
# 主入口
# ============================================================================

# 主流程：计算版本 -> build -> stage -> tar -> cleanup
main() {
  local project_dir dist_dir build_output_dir version staged_basename staged_dir tar_path

  project_dir="$(get_project_dir)"
  dist_dir="$(get_dist_dir "$project_dir")"
  build_output_dir="$(get_build_output_dir "$project_dir")"

  check_dependencies
  prepare_dist_dir "$dist_dir"

  version="$(resolve_version "$project_dir")"
  staged_basename="hmi-status-$version"
  staged_dir="$dist_dir/$staged_basename"
  tar_path="$dist_dir/${staged_basename}.tar"

  log_info "项目目录：$project_dir"
  log_info "版本标识：$version"
  log_info "输出文件：$tar_path"

  # 若已存在同名 tar，先删除避免混淆
  rm -f "$tar_path"

  run_build "$project_dir" "$build_output_dir"
  stage_artifacts "$build_output_dir" "$staged_dir"
  create_tarball "$dist_dir" "$staged_basename" "$tar_path"
  cleanup_intermediate "$staged_dir"

  log_success "打包完成，仅保留：$tar_path"
}

main "$@"