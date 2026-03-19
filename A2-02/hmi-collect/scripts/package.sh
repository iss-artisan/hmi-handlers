#!/bin/bash
#
# collect-handler (hmi-collect) 发布打包脚本
#
# 功能：
# - 执行 `build.sh` 生成可部署目录包（venv/app/start.sh）
# - 自动获取当前 git tag/分支作为版本号（不拼接 commit id）
# - 将产物放入 dist/ 并打包为 .tar
# - 清理中间目录，仅保留最终 .tar
#
# 用法：
#   ./scripts/package.sh
#   ./scripts/package.sh [--dist-dir <dist目录>] [--keep-dir]
#
# 说明：
# - 默认输出：<PROJECT_DIR>/dist/hmi-collect-<version>.tar
# - 默认会删除 dist/ 下的临时目录，仅保留 .tar（如需保留目录用于现场排查，加 --keep-dir）
#
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SCRIPTS_DIR="$PROJECT_DIR/scripts"
DIST_DIR="$PROJECT_DIR/dist"
KEEP_DIR="false"

log_info() { echo "[INFO] $1"; }
log_success() { echo "[SUCCESS] $1"; }
log_error() { echo "[ERROR] $1" >&2; }

usage() {
  cat <<'EOF'
用法：
  ./scripts/package.sh
  ./scripts/package.sh [--dist-dir <dist目录>] [--keep-dir]

参数：
  --dist-dir <path>  指定 dist 输出目录（默认：<PROJECT_DIR>/dist）
  --keep-dir         保留 dist/ 下的目录包（默认仅保留 .tar）
  -h, --help          显示帮助
EOF
}

sanitize_version() {
  # 将版本字符串规范化为文件名安全字符
  # - 空白/斜杠等替换为 '-'
  # - 去掉潜在的控制字符
  local v="$1"
  v="${v//$'\n'/}"
  v="${v//$'\r'/}"
  v="${v// /-}"
  v="${v//\//-}"
  v="${v//\\/-}"
  v="${v//:/-}"
  v="${v//@/-}"
  v="${v//#/-}"
  v="${v//\?/-}"
  v="${v//\*/-}"
  v="${v//\"/-}"
  v="${v//\'/-}"
  echo "$v"
}

get_version() {
  cd "$PROJECT_DIR"

  if command -v git >/dev/null 2>&1 && git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    # 优先：当前 commit 是否有 tag（更符合发布语义）
    if git describe --tags --exact-match >/dev/null 2>&1; then
      sanitize_version "$(git describe --tags --exact-match)"
      return 0
    fi

    # 次选：分支名（不拼接 commit id）
    local branch
    branch="$(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo "unknown-branch")"
    sanitize_version "${branch}"
    return 0
  fi

  # 兜底：无 git 环境时使用时间戳
  sanitize_version "no-git-$(date +%Y%m%d%H%M%S)"
}

parse_args() {
  while [ "$#" -gt 0 ]; do
    case "$1" in
      --dist-dir)
        if [ "$#" -lt 2 ]; then
          log_error "--dist-dir 需要一个路径参数"
          exit 2
        fi
        DIST_DIR="$2"
        shift 2
        ;;
      --keep-dir)
        KEEP_DIR="true"
        shift 1
        ;;
      -h|--help)
        usage
        exit 0
        ;;
      *)
        log_error "未知参数: $1"
        usage
        exit 2
        ;;
    esac
  done
}

main() {
  parse_args "$@"

  if [ ! -x "$SCRIPTS_DIR/build.sh" ]; then
    log_error "未找到可执行的 build.sh：$SCRIPTS_DIR/build.sh"
    exit 1
  fi

  mkdir -p "$DIST_DIR"

  local version pkg_name out_dir tar_path
  version="$(get_version)"
  pkg_name="hmi-collect-${version}"
  out_dir="$DIST_DIR/$pkg_name"
  tar_path="$DIST_DIR/${pkg_name}.tar"

  log_info "项目目录: $PROJECT_DIR"
  log_info "输出目录: $DIST_DIR"
  log_info "版本标识: $version"

  # 清理旧产物（避免内容混淆）
  rm -rf "$out_dir"
  rm -f "$tar_path"

  log_info "开始执行 build.sh 生成目录包..."
  "$SCRIPTS_DIR/build.sh" "$out_dir"
  log_success "目录包生成完成：$out_dir"

  log_info "正在生成 tar 包..."
  tar -C "$DIST_DIR" -cf "$tar_path" "$pkg_name"
  log_success "tar 包生成完成：$tar_path"

  if [ "$KEEP_DIR" != "true" ]; then
    rm -rf "$out_dir"
    log_info "已清理中间目录产物：$out_dir"
  else
    log_info "已保留目录产物（--keep-dir）：$out_dir"
  fi

  echo ""
  echo "============================================================"
  echo "  package.sh 打包完成！"
  echo "============================================================"
  echo "产物：$tar_path"
  echo ""
  echo "部署示例："
  echo "  tar -xf $(basename "$tar_path") && cd $pkg_name && ./start.sh"
  echo "============================================================"
}

main "$@"