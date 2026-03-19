#pragma once
#define BOOST_BIND_GLOBAL_PLACEHOLDERS
#include <cstdint>

// 能力上报模块：
// - 从 settings 中读取上报目标（host/port/url）与频率配置
// - 周期性向 collector-handler 上报本服务能力与地址信息
// - 在程序启动时由 startServer() 调用一次即可

void startCapabilitiesReporter();

