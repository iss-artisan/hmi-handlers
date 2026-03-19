# HMI Broadcast Service

语音播报服务 - 基于 Clean Architecture 的 Python 异步微服务。

## 项目概述

HMI Broadcast Service 是一个语音播报中间件服务，负责接收来自外部的 HTTP 语音播报请求，将其转换为 WebSocket 消息发送到语音播报服务，

## 架构设计

项目采用企业级分层架构，支持长期维护和扩展：

```
src/
├── api/                     # API 路由层
│   └── v2/                  # API 版本 2
│       ├── dependencies.py  # 依赖注入
│       ├── endpoints/       # 端点实现
│       ├── router.py        # 路由聚合
│
├── core/                    # 核心配置层
│   ├── config.py            # 配置管理
│   ├── exceptions.py        # 自定义异常
│
├── domain/                  # 领域层
│   ├── enums.py             # 枚举类型
│   └── schemas.py           # Pydantic 模型
│
├── application/             # 应用服务层
│   ├── interfaces/          # 接口定义
│   ├── services.py          # 业务服务
│   └── use_cases.py         # 用例编排
│
├── infrastructure/          # 基础设施层
│   ├── external/            # 外部服务集成
│
├── tests/                   # 测试目录
│   └── conftest.py          # pytest 配置
│
└── main.py                  # 主入口
```

## 技术栈

- **Python 3.10+**
- **FastAPI** - 现代化 Web 框架
- **Uvicorn** - ASGI 服务器
- **WebSockets** - 异步 WebSocket 客户端
- **aiohttp** - 异步 HTTP 客户端
- **PyYAML** - 配置文件解析
- **Pydantic** - 数据验证和序列化
- **loguru** - 日志记录
- **Poetry** - 依赖管理
- **black** - 代码格式化
- **flake8** - 代码检查

## 功能特性

- ✅ RESTful HTTP API (版本化设计)
- ✅ WebSocket 连接到语音播报服务
- ✅ 自动重连机制
- ✅ 播报状态查询
- ✅ 健康检查端点
- ✅ 完整的日志记录
- ✅ Clean Architecture 分层
- ✅ 依赖注入管理

## 快速开始

### 环境要求

- Python 3.10 或更高版本
- Poetry 依赖管理工具
- Linux 系统（支持 systemd）

### 安装

```bash
# 安装 Poetry（如果尚未安装）
curl -sSL https://install.python-poetry.org | python3 -

# 安装项目依赖
poetry install
```

### 配置

编辑配置文件 `config/config.yaml`：

```yaml
app:
  name: "hmi-broadcast"
  version: "2.0.0"

http_server:
  host: "0.0.0.0"
  port: 8080

websocket:
  uri: "ws://127.0.0.1:12222/ws/api"
  headers:
    x-topics: "hospital"
    x-api-key: "test-api-key"

database:
  path: "/data/hmi/hmi-recorder/data_collection.db"
```

### 运行

```bash
# 使用 Poetry 运行
poetry run python -m src/main,py
```

### 构建部署包

```bash
# 使用构建脚本生成部署包
chmod +x scripts/build.sh
./scripts/build.sh

# 构建完成后，部署包位于 hmi-broadcast-package/ 目录
# 包含完整的运行环境和服务脚本
```

### 部署到生产环境

```bash
# 进入部署包目录
cd hmi-broadcast-package

# 运行安装脚本
chmod +x install.sh
sudo ./install.sh

```

## 代码质量

```bash
# 使用 Poetry 格式化代码
poetry run black .

# 代码检查
poetry run flake8 .

# 完整检查（格式化 + Lint）
poetry run black . && poetry run flake8 .
```

## 配置说明

### 主要配置项

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| app.name | 应用名称 | hmi-broadcast |
| http_server.host | HTTP监听地址 | 0.0.0.0 |
| http_server.port | HTTP监听端口 | 8080 |
| websocket.uri | WebSocket服务地址 | ws://127.0.0.1:12222/ws/api |
| database.path | SQLite数据库路径 | /data/hmi/hmi-recorder/data_collection.db |
| queue.max_size | 消息队列最大大小 | 1000 |

## 日志

日志文件位置：`/data/hmi/logs/hmi_broadcast.log`

日志级别可通过配置文件设置。