// logger.cpp
#include "logger.h"

#include <filesystem>

#include "settings.h"

constexpr auto LOG_FILE_NAME = "hmi-acquire-camera.log";
constexpr size_t MAX_SIZE = 10 * 1024 * 1024;
constexpr size_t MAX_FILES = 2;
Logger& logger = Logger::getInstance();

namespace
{
// 组合最终日志文件路径（log_dir + "/" + LOG_FILE_NAME），带缓存
std::string getLogPath()
{
    static std::string cached_path;
    if (!cached_path.empty()) {
        return cached_path;
    }
    std::string dir = settings::Settings::instance().getLogDir();
    if (!dir.empty() && dir.back() == '/') {
        cached_path = dir + LOG_FILE_NAME;
    } else {
        cached_path = dir + "/" + LOG_FILE_NAME;
    }
    return cached_path;
}
}  // namespace
// 获取单例实例
Logger& Logger::getInstance()
{
    static Logger instance;
    return instance;
}

// 构造函数
Logger::Logger()
{
    try {
        // 确保日志目录存在
        std::filesystem::path log_dir = std::filesystem::path(getLogPath()).parent_path();
        if (!std::filesystem::exists(log_dir)) {
            std::filesystem::create_directories(log_dir);
        }

        // 创建支持滚动的日志器
        auto file_sink = std::make_shared<spdlog::sinks::rotating_file_sink_mt>(
            getLogPath(),
            MAX_SIZE,
            MAX_FILES
        );
        file_sink->set_pattern("[%Y-%m-%d %H:%M:%S.%f] [%^%l%$] [%s:%#] %v");

        // 添加控制台输出，方便调试
        auto console_sink = std::make_shared<spdlog::sinks::stdout_color_sink_mt>();
        console_sink->set_pattern("[%Y-%m-%d %H:%M:%S.%f] [%^%l%$] [%s:%#] %v");

        // 使用多个sink
        std::vector<spdlog::sink_ptr> sinks{file_sink, console_sink};

        // 初始化异步线程池（队列大小8192，1个工作线程）
        spdlog::init_thread_pool(8192, 1);
        spdlog::flush_every(std::chrono::seconds(1));

        // 创建异步日志器
        logger = std::make_shared<spdlog::async_logger>(
            "async_logger",
            sinks.begin(),
            sinks.end(),
            spdlog::thread_pool(),
            spdlog::async_overflow_policy::block
        );

        // 注册到注册表以便于全局访问
        spdlog::register_logger(logger);

        // 设置日志级别
        logger->set_level(spdlog::level::info);
    } catch (const spdlog::spdlog_ex& ex) {
        std::cerr << "Logger initialization failed: " << ex.what() << std::endl;
        // 抛出异常，确保程序知道日志系统初始化失败
        throw std::runtime_error(std::string("Logger initialization failed: ") + ex.what());
    }
}
// 析构函数
Logger::~Logger()
{
    if (logger) {
        logger->flush();
        spdlog::drop_all();
        std::cout << "Logger destroyed" << std::endl;
    }
}
