# hmi-acquire-mcap

一个基于 FastAPI 的 MCAP 采集服务。服务根据机器人机型和末端执行器类型，启动多个 `ros2 bag record` 进程采集 ROS2 topic，并提供标准 HTTP 接口给上层系统调用。

## 功能

- 提供 `health_check`、`collect_start`、`collect_over` 接口
- 根据 `machineType + endEffectorType` 解析 topic 配置
- 每个 entry 单独录制到一个 MCAP 目录
- 支持能力上报

## 运行前准备

- Python 3.10+
- 机器人环境可执行 `ros2` 命令
- 机器人环境存在 `/home/ros/setup_env.sh`

主要配置见 [scripts/config/config.yaml](scripts/config/config.yaml)：

- `server.port`：默认 `50004`
- `robot_info.source_priority`：当前推荐 `file`
- `robot_info.tq_info_path`：机器人信息文件路径
- `server.base_url`：默认 `/api/hmi-acquire-mcap/v2/`
- `record.env_setup_script`：默认 `/home/ros/setup_env.sh`

## 运行

机器人上建议使用 `venv`：

```bash
cd /home/ros/hmi/hmi-acquire-mcap
python3 -m venv .venv
source /home/ros/setup_env.sh
source .venv/bin/activate
python -m pip install --upgrade pip
pip install fastapi==0.104.1 "uvicorn[standard]==0.24.0" httpx==0.25.2 PyYAML==6.0.2 loguru==0.7.1 pydantic==2.5.3
python -m src.main
```

## 快捷打包部署（pyc 离线包）

为了方便在开发机打包并在机器人无外网环境部署，项目提供了 `scripts/package.sh`：

```bash
cd /path/to/hmi-acquire-mcap
bash scripts/package.sh
```

> 说明：脚本依赖 `bash + rsync + poetry`，建议在 Linux/WSL 环境执行。

脚本会自动完成：

- 复制项目到产物目录 `app/`
- 导出运行时依赖并创建 `venv/`
- 将 `src/` 编译为 `.pyc` 并删除源码 `.py`
- 生成 `start.sh`、`deploy.sh`、`DEPLOY.md`
- 输出可部署目录和压缩包

默认输出：

- `package-output/hmi-acquire-mcap-pyc/`
- `package-output/hmi-acquire-mcap-pyc.tar.gz`

推荐部署步骤：

```bash
# 1) 开发机打包
bash scripts/package.sh

# 2) 上传到机器人
scp package-output/hmi-acquire-mcap-pyc.tar.gz ros@<robot-ip>:/tmp/

# 3) 机器人上解压
cd /tmp
tar -xzf hmi-acquire-mcap-pyc.tar.gz
cd hmi-acquire-mcap-pyc

# 4) 部署到正式目录
./deploy.sh /home/ros/hmi/hmi-acquire-mcap

# 5) 启动服务
cd /home/ros/hmi/hmi-acquire-mcap
./start.sh
```

补充说明：

- `start.sh` 使用包内 `venv/bin/python` 启动，不会在线安装依赖
- 如需指定自定义配置，可在启动前设置 `HMI_ACQUIRE_MCAP_CONFIG`
- 如需自定义打包输出目录，可使用：

```bash
bash scripts/package.sh /tmp/hmi-acquire-mcap-pyc
```

启动后服务监听：

```text
http://0.0.0.0:50004
```

## 测试

本机检查：

```bash
curl http://127.0.0.1:50004/api/hmi-acquire-mcap/v2/health_check
```

APIFOX 环境地址：

```text
http://<robot-ip>:50004
```

开始采集：

```http
POST /api/hmi-acquire-mcap/v2/collect_start
Content-Type: application/json
```

```json
{
  "episodeId": 1,
  "localPath": "/tmp/mcap-test-1"
}
```

结束采集：

```http
POST /api/hmi-acquire-mcap/v2/collect_over
Content-Type: application/json
```

```json
{
  "episodeId": 1
}
```

采集成功后可在机器人上检查：

```bash
ps -ef | grep "ros2 bag record"
ls -R /tmp/mcap-test-1/record
```

## 说明

- 每次录制建议使用新的 `localPath`
- 如果 `metadata.yaml` 中 `message_count=0`，优先检查是否正确加载了 `/home/ros/setup_env.sh`
