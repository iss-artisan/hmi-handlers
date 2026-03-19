#pragma once
#define BOOST_BIND_GLOBAL_PLACEHOLDERS
#include <boost/asio.hpp>
#include <iostream>

#include "logger.h"
#include "realSenseCamera.h"

// 声明外部WebSocket服务器
extern WebSocketServer ws_server;

// 启动 HTTP 与 WebSocket 服务，端口等参数从配置文件加载
void startServer();