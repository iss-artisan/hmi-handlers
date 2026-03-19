# HMI Status Handler

基于 Clean Architecture 的 FastAPI 服务，用于机器人状态监控与控制。

## 功能特性

- **健康检查（Health Check）**：处理器健康状态监控
- **关节传感器（Joint Sensors）**：获取电机 / 关节传感器状态
- **电池状态（Battery Status）**：监控电池状态与电量百分比
- **VR 设备状态（VR Device Status）**：监控 VR 设备健康状态
- **控制（Control）**：查询与设置机器人控制参数
- **故障信息（Fault Info）**：获取机器人故障信息
- **机器人信息（Robot Info）**：获取机器人基础信息
- **Agent 集成（Agent Integration）**：自动向 Agent 服务注册
- **心跳（Heartbeat）**：周期性向 Agent 上报心跳
- **ROS 2 集成（ROS 2 Integration）**：订阅机器人相关话题（可选）

## 项目结构（Architecture）

```
src/
├── api/                          # API路由层
│   └── v2/                       # API版本2
│       ├── endpoints/            # 端点实现
│       └── router.py            # 路由聚合
├── core/                         # 核心配置
│   ├── config.py                 # 应用配置
│   ├── exceptions.py             # 自定义异常
│   └── events.py                 # 生命周期事件
├── domain/                       # 领域层
│   ├── schemas/                  # Pydantic模型
│   └── enums/                    # 枚举类型
├── application/                  # 应用服务层
│   ├── services/                 # 业务服务
│   └── interfaces/               # 接口定义
├── infrastructure/               # 基础设施层
│   ├── external/                 # 外部服务集成
│   │   ├── ros2_client_impl.py  # ROS 2客户端
│   │   └── agent_client_impl.py # Agent客户端
│   └── tasks/                    # 任务调度
│       └── heartbeat_scheduler.py # 心跳调度器
└── shared/                       # 共享组件
    ├── logger.py                 # 日志配置
    └── utils.py                  # 工具函数
```

## 技术栈（Technology Stack）

- Python 3.10+
- FastAPI 0.104+
- Pydantic 2.5+
- Loguru（日志）
- APScheduler（任务调度）
- httpx（HTTP 客户端）
- Poetry（依赖管理）
- pytest（测试）

## 安装与环境准备（Installation）

### 前置条件（Prerequisites）

```bash
# Python 3.10+
python --version

# 可选：ROS 2（用于真实机器人集成）
ros2 --version
```

### 开发环境初始化（Setup - development）

```bash
# 安装 Poetry
curl -sSL https://install.python-poetry.org | python3 -

# 安装依赖（运行时 + 开发依赖）
poetry install

# 复制环境变量配置
cp .env.example .env

# 根据实际环境修改 .env
nano .env
```

## 配置说明（Configuration）

关键环境变量（参考 `.env.example`）：

```bash
# 服务配置
HOST=0.0.0.0
PORT=5000
WS_PORT=5015

# Agent 配置
AGENT_BASE_URL=http://10.56.234.123
AGENT_PORT=8000
HEARTBEAT_INTERVAL=30

# ROS 2 配置
ROS_DOMAIN_ID=0
ROS_TIMEOUT=5

# 话题配置
JOINT_STATES_TOPIC=/agiros_joint_states
VR_STATUS_TOPIC=/vr_status
MACHINE_DATA_TOPIC=/machine_data_topic
```

### 打包 / 运行时依赖（Setup - build/runtime）

本项目在打包时使用 `requirements-runtime.txt` 作为**运行时依赖清单**：

- 该文件通过下面命令从 `pyproject.toml` 导出（**不包含 dev 依赖**）：

```bash
poetry export -f requirements.txt --without-hashes --without dev > requirements-runtime.txt
```

- `scripts/build.sh` 会在打包目录中创建一个虚拟环境，并仅根据 `requirements-runtime.txt` 安装运行时需要的库，从而避免将 `poetry`、`virtualenv` 等构建工具及其依赖（如 `dulwich`、`zstandard` 等）打入最终包，减小体积。

如果你更新了 `pyproject.toml` 中的运行时依赖，请重新执行上述命令，刷新 `requirements-runtime.txt` 后再执行打包脚本。

## 使用说明（Usage）

### 开发模式（Development）

```bash
# 启动服务（支持自动重载）
poetry run python src/main.py
```

## 代码质量（Code Quality）

```bash
# 代码格式化
poetry run black src/

# 代码静态检查
poetry run flake8 src/
```

## ROS 2 集成（ROS 2 Integration）

启用 ROS 2 集成：

1. 安装 ROS 2 Humble（或更高版本）
2. 加载 ROS 2 环境：
   ```bash
   source /opt/ros/humble/setup.bash
   ```
3. 确保相关 ROS 2 话题有数据发布
4. 在 `.env` 中配置对应话题名称

## 监控与日志（Monitoring）

日志输出位置：
- 控制台（stdout）
- `logs/app_YYYY-MM-DD.log`（全部日志）
- `logs/error_YYYY-MM-DD.log`（错误日志）

## 常见问题排查（Troubleshooting）
请确认相关话题正在发布数据：
```bash
ros2 topic list
ros2 topic echo /agiros_joint_states
```

