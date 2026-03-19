#include "settings.h"

#include <boost/property_tree/json_parser.hpp>
#include <cerrno>
#include <cstring>
#include <fstream>
#include <iostream>
#include <sstream>

namespace settings
{
namespace pt = boost::property_tree;

namespace
{
constexpr const char* CONFIG_PATH = "/data/hmi/hmi-acquire-camera/hmi-acquire-camera.json";
constexpr const char* DEFAULT_LOG_DIR = "/data/hmi/logs";

std::uint32_t getUint32Value(const pt::ptree& cfg, const char* key, std::uint32_t defaultValue)
{
    try {
        auto val = cfg.get<std::uint32_t>(key);
        // std::cerr << "[settings] 读取 " << key << " = " << val << " (作为 uint32)" << std::endl;
        return val;
    } catch (const pt::ptree_bad_path&) {
        std::cerr << "[settings] 键 " << key << " 不存在，使用默认值 " << defaultValue << std::endl;
        return defaultValue;
    } catch (const pt::ptree_bad_data&) {
        try {
            std::string val = cfg.get<std::string>(key);
            auto numVal = static_cast<std::uint32_t>(std::stoul(val));
            std::cerr << "[settings] 读取 " << key << " = " << numVal << " (从字符串 '" << val
                      << "' 转换为 uint32)" << std::endl;
            return numVal;
        } catch (const std::exception& e) {
            std::cerr << "[settings] 键 " << key << " 的值无法转换为 uint32: " << e.what()
                      << "，使用默认值 " << defaultValue << std::endl;
            return defaultValue;
        }
    }
}

int getIntValue(const pt::ptree& cfg, const char* key, int defaultValue)
{
    try {
        auto val = cfg.get<int>(key);
        // std::cerr << "[settings] 读取 " << key << " = " << val << " (作为 int)" << std::endl;
        return val;
    } catch (const pt::ptree_bad_path&) {
        std::cerr << "[settings] 键 " << key << " 不存在，使用默认值 " << defaultValue << std::endl;
        return defaultValue;
    } catch (const pt::ptree_bad_data&) {
        try {
            std::string val = cfg.get<std::string>(key);
            auto numVal = std::stoi(val);
            std::cerr << "[settings] 读取 " << key << " = " << numVal << " (从字符串 '" << val
                      << "' 转换为 int)" << std::endl;
            return numVal;
        } catch (const std::exception& e) {
            std::cerr << "[settings] 键 " << key << " 的值无法转换为 int: " << e.what()
                      << "，使用默认值 " << defaultValue << std::endl;
            return defaultValue;
        }
    }
}

std::uint16_t getPortValue(const pt::ptree& cfg, const char* key, std::uint16_t defaultValue)
{
    try {
        // 先尝试直接读取 uint16_t
        auto val = cfg.get<std::uint16_t>(key);
        // std::cerr << "[settings] 读取 " << key << " = " << val << " (作为整数)" << std::endl;
        return val;
    } catch (const pt::ptree_bad_path&) {
        // 键不存在
        std::cerr << "[settings] 键 " << key << " 不存在，使用默认值 " << defaultValue << std::endl;
        return defaultValue;
    } catch (const pt::ptree_bad_data&) {
        try {
            // 如果是字符串类型，尝试转换
            std::string val = cfg.get<std::string>(key);
            auto numVal = static_cast<std::uint16_t>(std::stoul(val));
            std::cerr << "[settings] 读取 " << key << " = " << numVal << " (从字符串 '" << val
                      << "' 转换)" << std::endl;
            return numVal;
        } catch (const std::exception& e) {
            std::cerr << "[settings] 键 " << key << " 的值无法转换为整数: " << e.what()
                      << "，使用默认值 " << defaultValue << std::endl;
            return defaultValue;
        }
    }
}

std::string getStringValue(const pt::ptree& cfg, const char* key, const std::string& defaultValue)
{
    try {
        // 先尝试直接读取 string
        auto val = cfg.get<std::string>(key);
        // std::cerr << "[settings] 读取 " << key << " = '" << val << "' (作为字符串)" << std::endl;
        return val;
    } catch (const pt::ptree_bad_path&) {
        std::cerr << "[settings] 键 " << key << " 不存在，使用默认值 '" << defaultValue << "'"
                  << std::endl;
        return defaultValue;
    } catch (const pt::ptree_bad_data&) {
        try {
            // 如果是整数类型，转换为字符串
            auto numVal = cfg.get<std::uint16_t>(key);
            auto strVal = std::to_string(numVal);
            std::cerr << "[settings] 读取 " << key << " = '" << strVal << "' (从整数 " << numVal
                      << " 转换)" << std::endl;
            return strVal;
        } catch (const std::exception& e) {
            std::cerr << "[settings] 键 " << key << " 的值无法转换为字符串: " << e.what()
                      << "，使用默认值 '" << defaultValue << "'" << std::endl;
            return defaultValue;
        }
    }
}
}  // namespace

Settings& Settings::instance()
{
    static Settings inst;
    return inst;
}

Settings::Settings()
{
    load();
}

const pt::ptree& Settings::getConfig() const
{
    return config_;
}

const pt::ptree& Settings::getModules() const
{
    return modules_;
}

std::string Settings::getLogDir() const
{
    return logDir_;
}

std::uint16_t Settings::getHttpPort() const
{
    return httpPort_;
}

std::uint16_t Settings::getWsPort() const
{
    return wsPort_;
}

std::string Settings::getBaseUrl() const
{
    return baseUrl_;
}

std::string Settings::getWsBaseUrl() const
{
    return wsBaseUrl_;
}

std::string Settings::getHost() const
{
    return host_;
}

std::string Settings::getHandlerName() const
{
    return handlerName_;
}

std::string Settings::getCapabilitiesReportHost() const
{
    return capabilitiesReportHost_;
}

std::uint16_t Settings::getCapabilitiesReportPort() const
{
    return capabilitiesReportPort_;
}

std::string Settings::getCapabilitiesReportUrl() const
{
    return capabilitiesReportUrl_;
}

std::uint32_t Settings::getCapabilitiesReportIntervalMs() const
{
    return capabilitiesReportIntervalMs_;
}

int Settings::getCapabilitiesReportMaxTimes() const
{
    return capabilitiesReportMaxTimes_;
}

void Settings::load()
{
    try {
        std::cerr << "[settings] 尝试读取配置文件：" << CONFIG_PATH << std::endl;
        std::ifstream configFile(CONFIG_PATH);
        if (!configFile.is_open()) {
            std::cerr << "[settings] 配置文件打开失败，使用默认配置：" << CONFIG_PATH
                      << " (errno=" << errno << ", " << std::strerror(errno) << ")" << std::endl;

            // 默认配置
            config_.clear();
            config_.put("handlerName", "hmi-acquire-camera");
            config_.put("host", "127.0.0.1");
            config_.put("port", 50005);
            config_.put("base_url", "/api/hmi-acquire-camera/v2/");
            config_.put("ws_port", 50006);
            config_.put("ws_base_url", "/media");
            config_.put("log_dir", DEFAULT_LOG_DIR);
            // 同步填充缓存字段
            handlerName_ = "hmi-acquire-camera";
            host_ = "127.0.0.1";
            httpPort_ = 50005;
            baseUrl_ = "/api/hmi-acquire-camera/v2/";
            wsPort_ = 50006;
            wsBaseUrl_ = "/media";
            logDir_ = DEFAULT_LOG_DIR;
            // 能力上报默认配置（POST 到 collector-handler）
            config_.put("capabilities_report.host", "127.0.0.1");
            config_.put("capabilities_report.port", 50000);
            config_.put("capabilities_report.url", "/api/collector-handler/v2/capabilities");
            config_.put("capabilities_report.interval_ms", 1000);
            config_.put("capabilities_report.max_times", -1);
            capabilitiesReportHost_ = "127.0.0.1";
            capabilitiesReportPort_ = 50000;
            capabilitiesReportUrl_ = "/api/collector-handler/v2/capabilities";
            capabilitiesReportIntervalMs_ = 1000;
            capabilitiesReportMaxTimes_ = -1;

            std::cerr << "[settings] 已创建默认配置" << std::endl;
            return;
        }

        // 读取配置文件
        pt::read_json(configFile, config_);
        std::cerr << "[settings] 配置文件读取成功" << std::endl;
        // 从 config_ 一次性解析出关键配置字段并缓存
        handlerName_ = getStringValue(config_, "handlerName", "hmi-acquire-camera");
        host_ = getStringValue(config_, "host", "127.0.0.1");
        httpPort_ = getPortValue(config_, "port", 50005);
        baseUrl_ = getStringValue(config_, "base_url", "/api/hmi-acquire-camera/v2/");
        wsPort_ = getPortValue(config_, "ws_port", 50006);
        wsBaseUrl_ = getStringValue(config_, "ws_base_url", "/media");
        logDir_ = getStringValue(config_, "log_dir", DEFAULT_LOG_DIR);
        // 能力上报配置，采用嵌套 JSON：capabilities_report.{host,port,url,interval_ms,max_times}
        capabilitiesReportHost_ =
            getStringValue(config_, "capabilities_report.host", "10.56.234.123");
        capabilitiesReportPort_ = getPortValue(config_, "capabilities_report.port", 50002);
        capabilitiesReportUrl_ = getStringValue(
            config_,
            "capabilities_report.url",
            "/api/collector-handler/v2/capabilities"
        );
        capabilitiesReportIntervalMs_ =
            getUint32Value(config_, "capabilities_report.interval_ms", 1000);
        capabilitiesReportMaxTimes_ =
            getIntValue(config_, "capabilities_report.max_times", -1);
        try {
            modules_ = config_.get_child("modules");
            std::cerr << "[settings] 成功读取 modules 配置子树" << std::endl;
        } catch (const pt::ptree_bad_path&) {
            modules_.clear();
            std::cerr << "[settings] 未找到 modules 字段，modules_ 使用空配置" << std::endl;
        }
    } catch (const std::exception& e) {
        std::cerr << "[settings] 读取配置文件失败，使用默认配置。错误: " << e.what() << std::endl;

        config_.clear();
        config_.put("handlerName", "hmi-acquire-camera");
        config_.put("host", "127.0.0.1");
        config_.put("port", 50005);
        config_.put("base_url", "/api/hmi-acquire-camera/v2/");
        config_.put("ws_port", 50006);
        config_.put("ws_base_url", "/media");
        config_.put("log_dir", DEFAULT_LOG_DIR);
        config_.put("capabilities_report.host", "10.56.234.123");
        config_.put("capabilities_report.port", 50002);
        config_.put("capabilities_report.url", "/api/collector-handler/v2/capabilities");
        config_.put("capabilities_report.interval_ms", 1000);
        config_.put("capabilities_report.max_times", -1);

        // 同步填充缓存字段
        handlerName_ = "hmi-acquire-camera";
        host_ = "127.0.0.1";
        httpPort_ = 50005;
        baseUrl_ = "/api/hmi-acquire-camera/v2/";
        wsPort_ = 50006;
        wsBaseUrl_ = "/media";
        logDir_ = DEFAULT_LOG_DIR;
        modules_.clear();
        capabilitiesReportHost_ = "10.56.234.123";
        capabilitiesReportPort_ = 50002;
        capabilitiesReportUrl_ = "/api/collector-handler/v2/capabilities";
        capabilitiesReportIntervalMs_ = 1000;
        capabilitiesReportMaxTimes_ = -1;

        std::cerr << "[settings] 已创建默认配置" << std::endl;
    }
}

}  // namespace settings