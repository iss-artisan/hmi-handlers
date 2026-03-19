#!/usr/bin/env bash
#
# hmi-acquire-mcap pyc 离线打包脚本
# 输出：可分发目录（app + venv + 启动脚本）及 tar.gz
# 用法：
#   ./scripts/package.sh [输出目录]
#
# 默认输出目录：
#   <project>/package-output/hmi-acquire-mcap-pyc

set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUTPUT_DIR="${1:-$PROJECT_DIR/package-output/hmi-acquire-mcap}"
APP_DIR="$OUTPUT_DIR/app"
VENV_DIR="$OUTPUT_DIR/venv"
BUILD_ROOT="$PROJECT_DIR/package-output"
REQUIREMENTS_FILE="$OUTPUT_DIR/requirements-runtime.txt"
ARCHIVE_PATH="$BUILD_ROOT/$(basename "$OUTPUT_DIR").tar.gz"

log_info() {
    echo "[INFO] $1"
}

log_success() {
    echo "[SUCCESS] $1"
}

log_error() {
    echo "[ERROR] $1" >&2
}

check_dependencies() {
    log_info "检查构建依赖..."

    if ! command -v python3 >/dev/null 2>&1; then
        log_error "未找到 python3，请安装 Python 3.10 或更高版本"
        exit 1
    fi

    if ! python3 - <<'PY'
import sys
raise SystemExit(0 if sys.version_info >= (3, 10) else 1)
PY
    then
        log_error "Python 版本过低，请使用 Python 3.10+"
        exit 1
    fi

    if ! command -v poetry >/dev/null 2>&1; then
        log_error "未找到 poetry，请先安装 poetry"
        exit 1
    fi

    if ! command -v rsync >/dev/null 2>&1; then
        log_error "未找到 rsync，请先安装 rsync"
        exit 1
    fi

    if ! command -v tar >/dev/null 2>&1; then
        log_error "未找到 tar，请先安装 tar"
        exit 1
    fi

    if ! poetry export --help >/dev/null 2>&1; then
        log_error "poetry 缺少 export 能力，请执行: poetry self add poetry-plugin-export"
        exit 1
    fi

    log_success "依赖检查完成"
}

create_build_dir() {
    log_info "创建构建目录: $OUTPUT_DIR"

    rm -rf "$OUTPUT_DIR"
    mkdir -p "$APP_DIR"
    mkdir -p "$BUILD_ROOT"

    log_success "构建目录创建完成"
}

copy_project_code() {
    log_info "复制项目代码..."

    rsync -aq \
          --exclude='.git' \
          --exclude='__pycache__' \
          --exclude='*.pyc' \
          --exclude='.pytest_cache' \
          --exclude='.mypy_cache' \
          --exclude='*.log' \
          --exclude='.venv' \
          --exclude='venv' \
          --exclude='dist' \
          --exclude='build' \
          --exclude='package-output' \
          --exclude='*.egg-info' \
          --exclude='tests' \
          --exclude='.env' \
          --exclude='scripts/package.sh' \
          "$PROJECT_DIR/" "$APP_DIR/"

    log_success "项目代码复制完成"
}

export_runtime_requirements() {
    log_info "从 pyproject.toml 导出运行时依赖..."

    cd "$PROJECT_DIR"

    if [ ! -f "$PROJECT_DIR/poetry.lock" ]; then
        log_info "检测到缺少 poetry.lock，正在生成..."
        poetry lock
    fi

    poetry export -f requirements.txt --without-hashes --without dev -o "$REQUIREMENTS_FILE"

    log_success "requirements-runtime.txt 导出完成"
}

create_venv_install_deps() {
    log_info "创建虚拟环境并安装依赖..."

    export_runtime_requirements

    python3 -m venv "$VENV_DIR"

    # shellcheck disable=SC1091
    source "$VENV_DIR/bin/activate"
    python -m pip install --upgrade pip -q
    python -m pip install -r "$REQUIREMENTS_FILE" -q
    deactivate || true

    log_success "虚拟环境和依赖安装完成（可离线部署）"
}

compile_to_pyc() {
    log_info "编译 Python 代码为字节码..."

    cd "$APP_DIR"

    # 使用打包后的 venv 解释器编译，确保 pyc 与运行解释器一致
    "$VENV_DIR/bin/python" -m compileall -b -q -f src/

    # 删除源码 .py，仅保留 .pyc
    find src/ -type f -name "*.py" -delete
    find src/ -type d -name "__pycache__" -exec rm -rf {} +

    log_success "代码编译为 pyc 完成"
}

create_start_script() {
    log_info "生成启动脚本..."

    cat > "$OUTPUT_DIR/start.sh" << 'EOF'
#!/usr/bin/env bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [ -f /home/ros/setup_env.sh ]; then
    # shellcheck disable=SC1091
    source /home/ros/setup_env.sh
fi

if [ ! -x "$SCRIPT_DIR/venv/bin/python" ]; then
    echo "[ERROR] 未找到 Python 解释器: $SCRIPT_DIR/venv/bin/python" >&2
    exit 1
fi

export PYTHONPATH="$SCRIPT_DIR/app:${PYTHONPATH:-}"
cd "$SCRIPT_DIR/app"
exec "$SCRIPT_DIR/venv/bin/python" -m src.main
EOF

    chmod +x "$OUTPUT_DIR/start.sh"

    log_success "启动脚本生成完成"
}

create_deploy_script() {
    log_info "生成部署脚本..."

    cat > "$OUTPUT_DIR/deploy.sh" << 'EOF'
#!/usr/bin/env bash
set -euo pipefail

PACKAGE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET_DIR="${1:-/home/ros/hmi/hmi-acquire-mcap}"

mkdir -p "$(dirname "$TARGET_DIR")"
rm -rf "$TARGET_DIR"
mkdir -p "$TARGET_DIR"
cp -r "$PACKAGE_DIR"/* "$TARGET_DIR/"

printf '\n部署完成：%s\n' "$TARGET_DIR"
printf '启动命令：cd %s ; ./start.sh\n' "$TARGET_DIR"
EOF

    chmod +x "$OUTPUT_DIR/deploy.sh"

    log_success "部署脚本生成完成"
}

create_deploy_doc() {
    log_info "生成部署说明..."

    cat > "$OUTPUT_DIR/DEPLOY.md" << 'EOF'
# hmi-acquire-mcap pyc 部署说明

## 1) 开发机打包

```bash
bash scripts/package.sh
```

## 2) 上传压缩包

```bash
scp package-output/hmi-acquire-mcap.tar.gz ros@<robot-ip>:/tmp/
```

## 3) 机器人解压并部署

```bash
cd /tmp
tar -xzf hmi-acquire-mcap.tar.gz
cd hmi-acquire-mcap
./deploy.sh /home/ros/hmi/hmi-acquire-mcap
```

## 4) 启动

```bash
cd /home/ros/hmi/hmi-acquire-mcap
./start.sh
```

## 说明
- 包内已包含 `venv`，启动时不再在线安装依赖
- `src/` 已编译为 `.pyc`
- 可通过环境变量指定配置：

```bash
export HMI_ACQUIRE_MCAP_CONFIG=/your/path/config.yaml
```
EOF

    log_success "部署说明生成完成"
}

create_archive() {
    log_info "生成压缩包..."

    rm -f "$ARCHIVE_PATH"
    tar -czf "$ARCHIVE_PATH" -C "$(dirname "$OUTPUT_DIR")" "$(basename "$OUTPUT_DIR")"

    log_success "压缩包生成完成"
}

main() {
    echo "============================================================"
    echo "  hmi-acquire-mcap pyc 打包脚本"
    echo "============================================================"
    echo "项目目录: $PROJECT_DIR"
    echo "输出目录: $OUTPUT_DIR"
    echo "============================================================"

    check_dependencies
    create_build_dir
    copy_project_code
    create_venv_install_deps
    compile_to_pyc
    create_start_script
    create_deploy_script
    create_deploy_doc
    create_archive

    echo ""
    echo "============================================================"
    echo "  打包完成！"
    echo "============================================================"
    echo "输出目录: $OUTPUT_DIR"
    echo "压缩包: $ARCHIVE_PATH"
    echo "打包大小: $(du -sh "$OUTPUT_DIR" | cut -f1)"
    echo "============================================================"
}

main "$@"
