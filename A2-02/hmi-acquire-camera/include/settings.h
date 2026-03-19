#pragma once
#define BOOST_BIND_GLOBAL_PLACEHOLDERS
#include <boost/property_tree/ptree.hpp>
#include <cstdint>
#include <string>

namespace settings
{
// 全局配置单例
class Settings
{
public:
    // 获取单例实例
    static Settings& instance();

    // 获取完整配置树（只读引用）
    const boost::property_tree::ptree& getConfig() const;

    // 获取 modules 配置子树（只读引用）
    const boost::property_tree::ptree& getModules() const;

    // 各字段便捷访问接口
    std::string getLogDir() const;      // 日志目录前缀
    std::uint16_t getHttpPort() const;  // HTTP 端口
    std::uint16_t getWsPort() const;    // WebSocket 端口
    std::string getBaseUrl() const;     // HTTP 基础路径
    std::string getWsBaseUrl() const;   // WebSocket 路径前缀
    std::string getHost() const;        // 对外暴露的 host

    // 如有需要，可获取 handlerName
    std::string getHandlerName() const;

    // 能力上报相关配置
    std::string getCapabilitiesReportHost() const;
    std::uint16_t getCapabilitiesReportPort() const;
    std::string getCapabilitiesReportUrl() const;
    std::uint32_t getCapabilitiesReportIntervalMs() const;
    int getCapabilitiesReportMaxTimes() const;

private:
    Settings();
    void load();

    boost::property_tree::ptree config_;

    // 缓存的关键字段
    std::string handlerName_;
    std::string host_;
    std::string baseUrl_;
    std::string wsBaseUrl_;
    std::string logDir_;
    std::uint16_t httpPort_{50005};
    std::uint16_t wsPort_{50006};

    // 能力上报相关字段（上报到 collector-handler）
    std::string capabilitiesReportHost_;
    std::string capabilitiesReportUrl_;
    std::uint16_t capabilitiesReportPort_{50000};
    std::uint32_t capabilitiesReportIntervalMs_{1000};  // 默认 1s
    int capabilitiesReportMaxTimes_{-1};                // -1 表示无限上报

    // modules 字段对应的配置子树
    boost::property_tree::ptree modules_;
};

}  // namespace settings
