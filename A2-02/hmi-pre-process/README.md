## HMI Pre-process Handler

HMI 预处理服务，负责在采集完成后，对录制数据进行离线预处理（生成 `meta_info.json`、完整性/FPS 校验、MCAP → HDF5 关节数据转换等），并通过 Agent 接口回写预处理结果。

### 技术栈

- **Python**: 3.10+
- **Web 框架**: FastAPI
- **异步客户端**: httpx
- **日志**: loguru
- **任务调度**: APScheduler
- **数值/文件处理**: numpy、h5py、mcap
- **依赖管理**: Poetry
- **测试**: pytest、pytest-asyncio

### 项目结构

```text
hmi-pre-process/
├── src/
│   ├── api/
│   │   └── v2/
│   │       ├── endpoints/
│   │       │   ├── health_check.py      # 健康检查接口
│   │       │   └── preprocess.py        # 预处理开始/停止接口
│   │       └── router.py                # v2 路由聚合
│   ├── application/
│   │   └── services/
│   │       ├── preprocess_service.py    # 预处理主流程服务
│   │       ├── preprocess_task_manager.py  # 预处理任务管理（并发/取消）
│   │       └── record_post_process.py   # 同步预处理入口（meta/mcap 等）
│   ├── domain/
│   │   └── models/
│   │       └── preprocess.py            # PreprocessContext 等领域模型
│   ├── infrastructure/
│   │   ├── preprocess/
│   │   │   ├── camera.py                # 相机配置相关处理
│   │   │   ├── integrity.py             # 文件完整性检查
│   │   │   ├── meta.py                  # meta_info.json 生成与更新
│   │   │   ├── mcap_to_h5.py            # MCAP → HDF5 关节数据转换
│   │   │   ├── parameters.py            # 预处理参数读取
│   │   │   └── paths.py                 # 配置文件路径定义
│   │   ├── mcap/
│   │   │   ├── mapping.py               # mcap_mapping.yaml 解析
│   │   │   └── ros2_deserializer.py     # ROS2 CDR 反序列化
│   │   ├── agent_client.py              # 与 Agent 通讯客户端
│   │   └── robot_info_client.py         # 机器人信息查询客户端
│   ├── shared/
│   │   └── robot_info.py                # 统一获取本机机器人信息
│   ├── core/
│   │   ├── config.py                    # 读取 config/app.yaml，构造 Settings
│   │   ├── api_models.py                # 通用 API 响应模型
│   │   ├── error_codes.py               # 错误码定义
│   │   └── exceptions.py                # 业务异常定义
│   └── main.py                          # FastAPI 应用入口
├── config/
│   ├── app.yaml                         # 主配置文件
│   ├── mcap_mapping.yaml                # MCAP topic/type 映射
│   ├── joint_name.json                  # 关节名（按机器/末端类型）
│   ├── joint_mapping.json               # 关节映射配置
│   ├── camera.json                      # 相机配置
│   └── file-integrity.json              # 文件完整性检查模板
├── scripts/
│   ├── build.sh                         # 打包脚本（生成可分发目录）
│   └── start.sh                         # 启动脚本（用于打包后的目录）
├── tests/                               # 单元/集成测试
├── pyproject.toml                       # Poetry 配置
└── README.md
```

### 配置说明

- **主配置文件**：`config/app.yaml`
  - **server**
    - `host`：服务监听地址，例如 `"0.0.0.0"`。
    - `port`：服务端口，例如 `50001`。
    - `baseUrl`：API 前缀，例如 `"/api/pre-process-handler/v2"`。
    - `handlerName`：handler 名称。
    - `reload`：开发模式下是否启用自动重载。
  - **agent**
    - `host` / `port`：Agent 服务地址和端口。
    - `basePath`：Agent API 前缀。
    - `capabilitiesPath`：能力上报接口路径。
    - `recordStatusPath`：采集记录状态回写接口路径。
    - `reportIntervalSeconds`：周期性上报能力间隔。
    - `timeoutSeconds`：HTTP 请求超时时间。
    - `enabled`：是否启用与 Agent 的集成功能。
  - **robotInfo**
    - Agent 用于查询本机机器人信息的 HTTP 接口配置（host/port/path/timeout）。
  - **mcap**
    - `mappingFile`：MCAP 映射文件路径，默认 `conf/mcap_mapping.yaml`。
    - `enableGripper`：是否启用 gripper 相关 MCAP 解析。
  - **logging**
    - `dir`：日志目录，默认 `/data/hmi/logs`。
    - `level`：日志级别，例如 `"INFO"`。
    - `maxSize` / `backupCount`：日志轮转策略。
  - **modules**
    - `preProcess.support`：是否支持预处理模块。

- **其他配置/数据文件**
  - `config/mcap_mapping.yaml`：MCAP topic/type 映射表。
  - `config/joint_name.json`：机器人/末端的关节名配置。
  - `config/joint_mapping.json`、`config/camera.json`、`config/file-integrity.json`：预处理过程中使用的辅助配置。

### 开发环境快速开始

1. 安装依赖（需 Python 3.10+）：

   ```bash
   # 安装 Poetry（如未安装）
   curl -sSL https://install.python-poetry.org | python3 -

   # 安装项目依赖
   poetry install
   ```

2. 启动开发服务器：

   ```bash
   poetry run python src/main.py
   ```

   或使用 uvicorn 显式启动：

   ```bash
   poetry run uvicorn main:app --host 0.0.0.0 --port 50001
   ```

3. 健康检查：

   ```bash
   curl http://localhost:50001/api/pre-process-handler/v2/health_check
   ```

### 打包与部署（离线环境）

本项目提供简单的打包脚本，可在没有 Python 和外网的目标主机上运行。

1. 在源码目录执行打包：

   ```bash
   chmod +x scripts/build.sh scripts/start.sh
   ./scripts/build.sh         # 默认输出目录为 ./pre-process-handler
   ```

2. 将输出目录复制到目标主机（示例）：

   ```bash
   scp -r pre-process-handler user@target:/opt/
   ```

3. 在目标主机上启动服务：

   ```bash
   cd /opt/pre-process-handler
   ./start.sh
   ```

4. 日志默认写入 `/data/hmi/logs/pre-process-handler.log`（具体路径以 `config/app.yaml` 为准）。

### 与 Agent 的交互约定

- **能力上报**
  - 由 `AgentClient.report_capabilities` 发起，向 `agent.basePath + capabilitiesPath` POST。
  - 主要字段：
    - `handlerName`
    - `host` / `port`
    - `baseUrl`
    - `modules`（能力列表，来源于配置 `modules`）。

- **记录状态回写**
  - 由 `AgentClient.update_record_status` 发起，向 `agent.basePath + recordStatusPath` PUT。
  - 主要字段：
    - `episodeId`
    - `statusInfo.collectStatus`
      - `7`：预处理成功
      - `6`：预处理失败
    - `preprocessInfo`（如存在），包含：
      - `fileSize`：录制目录总大小（字节）
      - `fpsCheck`：1 通过 / 2 失败
      - `integrityCheck`：1 通过 / 2 失败
    - `errorCode` / `errorMsg`：错误码与错误信息（失败时）。

### 测试与代码质量

- **运行测试**

  ```bash
  poetry run pytest
  ```
- **代码质量**

  ```bash
  # 代码格式化
  poetry run black src/

  # 代码检查
  poetry run flake8 src/
  ```
