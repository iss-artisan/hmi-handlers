# hmi-collect (collector-handler)

## 功能

- 接收 `hmi-acquire-mcap` / `hmi-acquire-camera` 上报的能力列表，并进行合并缓存
- 每 1 秒定时向 Agent 上报合并后的能力列表
- 提供 Agent 调用的采集编排接口：开始采集 / 结束采集 / 健康检测 / 相机预览 / 相机重启

## 运行

### 1) 安装依赖

```bash
cd A2-02/hmi-collect
poetry install
```

### 2) 配置环境变量（可选）

不使用 `.env`。请修改 `config/config.yaml`：

- `server`：本服务监听地址、端口、API 前缀
- `agent`：Agent 地址、上报开关、频率、超时
- `mcap` / `camera`：下游 handler 地址与超时
- `logging`：日志目录与滚动策略

### 3) 启动

```bash
poetry run uvicorn main:app --app-dir src --host 0.0.0.0 --port 5000
```

也可以直接用 `python` 启动（内部调用 uvicorn.run）：

```bash
poetry run python src/main.py
```

## 接口

所有接口统一返回：

```json
{ "code": 0, "message": "", "data": {} }
```

