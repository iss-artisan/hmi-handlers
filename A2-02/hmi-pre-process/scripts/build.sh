#!/bin/bash
#
# HMI Pre-process Handler 打包脚本（位于 scripts/）
# 将 FastAPI 应用打包为包含独立 Python 解释器的可分发包
# 用法: ./scripts/build.sh [输出目录]
#
# 输出:
#   - 打包目录包含: Python 虚拟环境 + 项目代码 + 依赖库
#   - 适用于无外网、无 Python 环境的部署主机

set -e

# ============================================================================
# 配置变量
# ============================================================================
# PROJECT_DIR 指向项目根目录（scripts 的上一级）
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUTPUT_DIR="${1:-$PROJECT_DIR/hmi-pre-process}"
VENV_DIR="$OUTPUT_DIR/venv"

# ============================================================================
# 日志函数
# ============================================================================
log_info() {
    echo "[INFO] $1"
}

log_success() {
    echo "[SUCCESS] $1"
}

log_warn() {
    echo "[WARN] $1"
}

log_error() {
    echo "[ERROR] $1" >&2
}

# ============================================================================
# 检查依赖
# ============================================================================
check_dependencies() {
    log_info "检查构建依赖..."

    # 检查 Python 3.10+
    if ! command -v python3 &> /dev/null; then
        log_error "未找到 python3，请安装 Python 3.10 或更高版本"
        exit 1
    fi

    PYTHON_VERSION=$(python3 --version | awk '{print $2}')
    log_info "检测到 Python 版本: $PYTHON_VERSION"

    # 检查 poetry（仅用于构建阶段导出依赖）
    if ! command -v poetry &> /dev/null; then
        log_error "未找到 poetry，请先安装: curl -sSL https://install.python-poetry.org | python3 -"
        exit 1
    fi

    # 检查 rsync
    if ! command -v rsync &> /dev/null; then
        log_error "未找到 rsync，请先安装"
        exit 1
    fi

    log_success "依赖检查完成"
}

# ============================================================================
# 导出运行时依赖清单
# ============================================================================
export_runtime_requirements() {
    log_info "从 pyproject.toml 导出运行时依赖到 requirements-runtime.txt..."
    cd "$PROJECT_DIR"

    # 确保已有 lock 文件，避免导出时产生多余输出
    if [ ! -f "$PROJECT_DIR/poetry.lock" ]; then
        log_info "检测到缺少 poetry.lock，正在生成..."
        poetry lock
    fi

    # 使用 -o 选项直接写入文件，避免日志混入 requirements
    poetry export -f requirements.txt --without-hashes --without dev -o requirements-runtime.txt

    log_success "requirements-runtime.txt 导出完成"
}

# ============================================================================
# 创建构建目录
# ============================================================================
create_build_dir() {
    log_info "创建构建目录: $OUTPUT_DIR"

    rm -rf "$OUTPUT_DIR"
    mkdir -p "$OUTPUT_DIR"

    log_success "构建目录创建完成"
}

# ============================================================================
# 复制项目代码
# ============================================================================
copy_project_code() {
    log_info "复制项目代码..."

    # 排除不必要的文件/目录
    rsync -aq \
          --exclude='.git' \
          --exclude='__pycache__' \
          --exclude='*.pyc' \
          --exclude='.pytest_cache' \
          --exclude='.mypy_cache' \
          --exclude='*.log' \
          --exclude='.venv' \
          --exclude='venv' \
          --exclude='env' \
          --exclude='dist' \
          --exclude='build' \
          --exclude='hmi-pre-process' \
          --exclude='*.egg-info' \
          --exclude='tests' \
          --exclude='.env' \
          --exclude='*.coverage*' \
          --exclude='scripts/build.sh' \
          "$PROJECT_DIR/" "$OUTPUT_DIR/app/"

    log_success "项目代码复制完成"
}

# ============================================================================
# 创建虚拟环境并安装依赖
# ============================================================================
create_venv_install_deps() {
    export PIP_INDEX_URL="https://pypi.tuna.tsinghua.edu.cn/simple"
    log_info "创建虚拟环境并安装依赖..."

    # 先导出最新的运行时依赖清单
    export_runtime_requirements

    log_info "创建虚拟环境到 $VENV_DIR..."
    python3 -m venv "$VENV_DIR"

    # 激活虚拟环境
    log_info "激活虚拟环境并安装依赖..."
    # shellcheck disable=SC1090
    source "$VENV_DIR/bin/activate"
    pip install --upgrade pip -q

    log_info "从 requirements-runtime.txt 安装运行时依赖..."
    pip install -r "$PROJECT_DIR/requirements-runtime.txt" -q

    log_success "虚拟环境和依赖安装完成（仅包含运行时库，可离线部署）"
}

# ============================================================================
# 编译为字节码
# ============================================================================
compile_to_pyc() {
    log_info "编译 Python 代码为字节码..."

    cd "$OUTPUT_DIR/app"

    # 只编译业务代码目录
    python3 -m compileall -b -q -f src/

    # 删除源码 .py 文件（保留 __init__.py 亦可，根据需要调整）
    find src/ -type f -name "*.py" -delete

    log_success "代码编译为字节码完成"
}

# ============================================================================
# 复制启动脚本
# ============================================================================
create_startup_scripts() {
    log_info "复制启动脚本..."

    if [ ! -f "$PROJECT_DIR/scripts/start.sh" ]; then
        log_error "未找到 scripts/start.sh，无法复制启动脚本"
        exit 1
    fi

    cp "$PROJECT_DIR/scripts/start.sh" "$OUTPUT_DIR/start.sh"
    chmod +x "$OUTPUT_DIR/start.sh"

    log_success "启动脚本复制完成"
}

# ============================================================================
# 主流程
# ============================================================================
main() {
    echo "============================================================"
    echo "  HMI Pre-process Handler 打包脚本"
    echo "============================================================"
    echo "项目目录: $PROJECT_DIR"
    echo "输出目录: $OUTPUT_DIR"
    echo "============================================================"
    echo ""

    rm -rf "$OUTPUT_DIR"
    check_dependencies           # 检查依赖
    create_build_dir             # 创建构建目录
    copy_project_code            # 复制项目代码
    create_venv_install_deps     # 创建虚拟环境并安装依赖
    compile_to_pyc               # 编译为字节码
    create_startup_scripts       # 创建启动脚本

    echo ""
    echo "============================================================"
    echo "  打包完成！"
    echo "============================================================"
    echo "输出目录: $OUTPUT_DIR"
    echo "打包大小: $(du -sh "$OUTPUT_DIR" | cut -f1)"
    echo ""
    echo "部署步骤:"
    echo "  1. 将打包目录复制到目标主机，例如: scp -r $(basename "$OUTPUT_DIR") user@host:/tmp/"
    echo "  3. 启动:   cd ./hmi-pre-process && ./start.sh"
    echo ""
    echo "============================================================"
}

# 执行主流程
main "$@"

