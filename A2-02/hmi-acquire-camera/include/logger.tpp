// logger.tpp
#pragma once
#include "logger.h"

template <typename... Args>
void Logger::info(const std::string& fmt, const Args&... args)
{
    logger->info(fmt, args...);
}

template <typename... Args>
void Logger::info_with_file_line(
    const char* file,
    int line,
    fmt::format_string<Args...> fmt,
    Args&&... args
)
{
    logger->log(
        spdlog::source_loc{file, line, ""},
        spdlog::level::info,
        fmt,
        std::forward<Args>(args)...
    );
}

template <typename... Args>
void Logger::warning(const std::string& fmt, const Args&... args)
{
    logger->warn(fmt, args...);
}

template <typename... Args>
void Logger::warning_with_file_line(
    const char* file,
    int line,
    fmt::format_string<Args...> fmt,
    Args&&... args
)
{
    logger->log(
        spdlog::source_loc{file, line, ""},
        spdlog::level::warn,
        fmt,
        std::forward<Args>(args)...
    );
}

template <typename... Args>
void Logger::error(const std::string& fmt, const Args&... args)
{
    logger->error(fmt, args...);
}

template <typename... Args>
void Logger::error_with_file_line(
    const char* file,
    int line,
    fmt::format_string<Args...> fmt,
    Args&&... args
)
{
    logger->log(
        spdlog::source_loc{file, line, ""},
        spdlog::level::err,
        fmt,
        std::forward<Args>(args)...
    );
}