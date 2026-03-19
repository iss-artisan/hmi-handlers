#!/bin/bash
#
# package.sh
# -----------------------------------------------------------------------------
# 目标：
# - 执行 scripts/build.sh 生成可部署目录
# - 自动获取当前版本（优先 tag，其次分支名/commit）
# - 将产物放入 dist/，命名为 hmi-pre-process-<version>，并打成 .tar 包
# - 清理中间产物，只保留 dist 下的 .tar
#
# 用法：
#   ./scripts/package.sh
#

set -euo pipefail

# ============================================================================
# 全局变量
# ============================================================================
# 项目根目录（scripts 的上一级）
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# 输出目录（最终 .tar 包会放在这里）
DIST_DIR="$PROJECT_DIR/dist"
# build.sh 路径
BUILD_SH="$PROJECT_DIR/scripts/build.sh"

# 工作目录（中间产物在这里生成，最后会删除）
WORK_DIR="$DIST_DIR/.package-work"

# 包名前缀（按你文件里的描述：hmi-pre-process）
PKG_PREFIX="hmi-pre-process"

# ============================================================================
# 日志函数
# ============================================================================
# 打印 INFO 级别日志
log_info() { echo "[INFO] $*"; }
# 打印 WARN 级别日志
log_warn() { echo "[WARN] $*" >&2; }
# 打印 ERROR 级别日志
log_error() { echo "[ERROR] $*" >&2; }

# ============================================================================
# 依赖检查
# ============================================================================
# 检查打包过程需要的外部命令是否存在
check_dependencies() {
  log_info "检查打包依赖..."

  if [ ! -x "$BUILD_SH" ]; then
    log_error "未找到或不可执行: $BUILD_SH"
    exit 1
  fi

  if ! command -v git >/dev/null 2>&1; then
    log_error "未找到 git，请先安装"
    exit 1
  fi

  if ! command -v tar >/dev/null 2>&1; then
    log_error "未找到 tar，请先安装"
    exit 1
  fi

  log_info "依赖检查完成"
}

# ============================================================================
# 版本号获取
# ============================================================================
# 获取当前代码版本：
# - 优先使用指向 HEAD 的 tag（最符合“版本发布”的语义）
# - 如果没有 tag，则使用当前分支名
# - 如果处于 detached HEAD 且无 tag，则使用短 commit id
get_version() {
  local tag=""
  local branch=""
  local sha=""

  cd "$PROJECT_DIR"

  # 取第一个指向 HEAD 的 tag（若有多个，取排序后的第一个）
  tag="$(git tag --points-at HEAD | sort | head -n 1 || true)"
  if [ -n "$tag" ]; then
    echo "$tag"
    return 0
  fi

  branch="$(git rev-parse --abbrev-ref HEAD 2>/dev/null || true)"
  if [ -n "$branch" ] && [ "$branch" != "HEAD" ]; then
    echo "$branch"
    return 0
  fi

  sha="$(git rev-parse --short HEAD 2>/dev/null || true)"
  if [ -n "$sha" ]; then
    echo "$sha"
    return 0
  fi

  # 理论上不会走到这里，兜底给一个 unknown
  echo "unknown"
}

# ============================================================================
# 名称安全化
# ============================================================================
# 将版本字符串转换为更适合作为文件名的一段：
# - 把空格、斜杠等替换为短横线
# - 去掉首尾短横线
sanitize_for_filename() {
  local raw="$1"
  # shellcheck disable=SC2001
  echo "$raw" | sed -e 's/[^0-9A-Za-z._-]\+/-/g' -e 's/^-//' -e 's/-$//'
}

# ============================================================================
# 目录准备
# ============================================================================
# 创建 dist 与工作目录，并清理历史中间产物
prepare_dirs() {
  log_info "准备输出目录..."
  mkdir -p "$DIST_DIR"
  rm -rf "$WORK_DIR"
  mkdir -p "$WORK_DIR"
}

# ============================================================================
# 执行 build.sh
# ============================================================================
# 调用 build.sh 将产物输出到指定目录
run_build() {
  local out_dir="$1"
  log_info "执行构建脚本，输出到: $out_dir"
  bash "$BUILD_SH" "$out_dir"
}

# ============================================================================
# 生成 tar 包
# ============================================================================
# 将目录打成 tar 包，输出到 dist 目录下
create_tarball() {
  local pkg_dir="$1"     # 完整目录路径：.../hmi-pre-process-<version>
  local tar_path="$2"    # 完整 tar 路径：.../hmi-pre-process-<version>.tar

  log_info "生成 tar 包: $tar_path"

  # 为了让 tar 内部路径更干净（顶层就是 hmi-pre-process-<version>），使用 -C 切换目录
  tar -cf "$tar_path" -C "$(dirname "$pkg_dir")" "$(basename "$pkg_dir")"

  log_info "tar 包生成完成"
}

# ============================================================================
# 清理中间产物
# ============================================================================
# 删除工作目录，仅保留 dist 下的 .tar 包
cleanup() {
  log_info "清理中间产物..."
  rm -rf "$WORK_DIR"
  log_info "清理完成"
}

# ============================================================================
# 主流程
# ============================================================================
# 串联上述步骤完成打包
main() {
  check_dependencies
  prepare_dirs

  local version_raw=""
  local version=""
  local pkg_name=""
  local pkg_dir=""
  local tar_path=""

  version_raw="$(get_version)"
  version="$(sanitize_for_filename "$version_raw")"

  if [ -z "$version" ]; then
    log_warn "版本号为空，使用 unknown 作为兜底"
    version="unknown"
  fi

  pkg_name="${PKG_PREFIX}-${version}"
  pkg_dir="$WORK_DIR/$pkg_name"
  tar_path="$DIST_DIR/${pkg_name}.tar"

  log_info "版本: $version_raw -> $version"
  log_info "包名: $pkg_name"

  # 先构建到工作目录（build.sh 会自己清理并创建输出目录）
  run_build "$pkg_dir"

  # 打 tar 到 dist
  create_tarball "$pkg_dir" "$tar_path"

  # 清理中间产物
  cleanup

  log_info "打包完成：$tar_path"
}

main "$@"