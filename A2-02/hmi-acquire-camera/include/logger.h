// logger.h
#pragma once
#include <spdlog/async.h>
#include <spdlog/fmt/fmt.h>
#include <spdlog/sinks/basic_file_sink.h>
#include <spdlog/sinks/rotating_file_sink.h>
#include <spdlog/sinks/stdout_color_sinks.h>
#include <spdlog/spdlog.h>

#include <iostream>
#include <memory>
#include <string>

// 定义宏，简化带文件名和行号的日志调用
#define LOG_INFO(fmt, ...) \
    logger.info_with_file_line(__FILE__, __LINE__, FMT_STRING(fmt), ##__VA_ARGS__)
#define LOG_WARN(fmt, ...) \
    logger.warning_with_file_line(__FILE__, __LINE__, FMT_STRING(fmt), ##__VA_ARGS__)
#define LOG_ERROR(fmt, ...) \
    logger.error_with_file_line(__FILE__, __LINE__, FMT_STRING(fmt), ##__VA_ARGS__)

// 单例模式
class Logger
{
public:
    static Logger& getInstance();
    // 封装不同的日志级别
    template <typename... Args>
    void info(const std::string& fmt, const Args&... args);

    template <typename... Args>
    void info_with_file_line(
        const char* file,
        int line,
        fmt::format_string<Args...> fmt,
        Args&&... args
    );

    template <typename... Args>
    void warning(const std::string& fmt, const Args&... args);

    template <typename... Args>
    void warning_with_file_line(
        const char* file,
        int line,
        fmt::format_string<Args...> fmt,
        Args&&... args
    );

    template <typename... Args>
    void error(const std::string& fmt, const Args&... args);

    template <typename... Args>
    void error_with_file_line(
        const char* file,
        int line,
        fmt::format_string<Args...> fmt,
        Args&&... args
    );

private:
    Logger();
    ~Logger();
    Logger(const Logger&) = delete;
    Logger& operator=(const Logger&) = delete;

    std::shared_ptr<spdlog::logger> logger;
};
#include "logger.tpp"
// 定义全局 Logger 实例
extern Logger& logger;
