#include "capabilitiesReporter.h"

#include <boost/beast/core.hpp>
#include <boost/beast/http.hpp>
#include <boost/beast/version.hpp>
#include <boost/property_tree/json_parser.hpp>
#include <chrono>
#include <cctype>
#include <cstdlib>
#include <sstream>
#include <string>
#include <thread>

#include "logger.h"
#include "settings.h"

namespace beast = boost::beast;
namespace http = beast::http;
using boost::asio::ip::tcp;

namespace
{
std::string escapeJsonString(const std::string& input)
{
    std::ostringstream ss;
    for (char c : input) {
        switch (c) {
            case '\"': ss << "\\\""; break;
            case '\\': ss << "\\\\"; break;
            case '\b': ss << "\\b"; break;
            case '\f': ss << "\\f"; break;
            case '\n': ss << "\\n"; break;
            case '\r': ss << "\\r"; break;
            case '\t': ss << "\\t"; break;
            default:
                // 对控制字符做最小保护（避免生成非法 JSON）
                if (static_cast<unsigned char>(c) < 0x20) {
                    ss << "\\u"
                       << std::hex << std::uppercase << (int)(unsigned char)c
                       << std::dec;
                } else {
                    ss << c;
                }
                break;
        }
    }
    return ss.str();
}

// 判断 ptree 是否表达“数组”：子节点的 key 全为空（property_tree 的数组约定）
bool is_ptree_array(const boost::property_tree::ptree& node)
{
    if (node.empty()) {
        return false;
    }
    for (const auto& kv : node) {
        if (!kv.first.empty()) {
            return false;
        }
    }
    return true;
}

bool try_parse_bool(const std::string& s, bool& out)
{
    if (s == "true" || s == "True" || s == "TRUE" || s == "1") {
        out = true;
        return true;
    }
    if (s == "false" || s == "False" || s == "FALSE" || s == "0") {
        out = false;
        return true;
    }
    return false;
}

bool try_parse_int64(const std::string& s, std::int64_t& out)
{
    if (s.empty()) {
        return false;
    }
    char* end = nullptr;
    errno = 0;
    long long v = std::strtoll(s.c_str(), &end, 10);
    if (errno != 0 || end == s.c_str() || *end != '\0') {
        return false;
    }
    out = static_cast<std::int64_t>(v);
    return true;
}

bool try_parse_double(const std::string& s, double& out)
{
    if (s.empty()) {
        return false;
    }
    char* end = nullptr;
    errno = 0;
    double v = std::strtod(s.c_str(), &end);
    if (errno != 0 || end == s.c_str() || *end != '\0') {
        return false;
    }
    out = v;
    return true;
}

// 将任意 ptree 节点递归序列化为 JSON（尽量输出正确类型）
std::string ptree_to_json(const boost::property_tree::ptree& node)
{
    // 1) 叶子节点：尝试 bool / number，否则字符串
    if (node.empty()) {
        const std::string v = node.get_value<std::string>();
        bool b = false;
        if (try_parse_bool(v, b)) {
            return b ? "true" : "false";
        }
        std::int64_t i = 0;
        if (try_parse_int64(v, i)) {
            return std::to_string(i);
        }
        double d = 0.0;
        if (try_parse_double(v, d)) {
            std::ostringstream oss;
            oss << d;
            return oss.str();
        }
        return "\"" + escapeJsonString(v) + "\"";
    }

    // 2) 数组节点
    if (is_ptree_array(node)) {
        std::ostringstream oss;
        oss << "[";
        bool first = true;
        for (const auto& kv : node) {
            if (!first) {
                oss << ",";
            }
            first = false;
            oss << ptree_to_json(kv.second);
        }
        oss << "]";
        return oss.str();
    }

    // 3) 对象节点
    std::ostringstream oss;
    oss << "{";
    bool first = true;
    for (const auto& kv : node) {
        if (!first) {
            oss << ",";
        }
        first = false;
        oss << "\"" << escapeJsonString(kv.first) << "\":" << ptree_to_json(kv.second);
    }
    oss << "}";
    return oss.str();
}

// 构造上报 JSON（不直接用 write_json，避免空数组变成 ""）
std::string build_capability_payload_json()
{
    auto& s = settings::Settings::instance();

    std::ostringstream oss;
    oss << "{";
    oss << "\"handlerName\":\"" << escapeJsonString(s.getHandlerName()) << "\",";
    oss << "\"host\":\"" << escapeJsonString(s.getHost()) << "\",";
    oss << "\"port\":" << s.getHttpPort() << ",";
    oss << "\"baseUrl\":\"" << escapeJsonString(s.getBaseUrl()) << "\",";
    oss << "\"wsPort\":" << s.getWsPort() << ",";
    oss << "\"wsBaseUrl\":\"" << escapeJsonString(s.getWsBaseUrl()) << "\",";

    // modules：逐模块输出，确保 config 为空时输出 []，support 输出布尔
    oss << "\"modules\":{";
    bool firstModule = true;
    const auto& modules = s.getModules();
    for (const auto& modKv : modules) {
        const std::string& modName = modKv.first;
        const auto& modTree = modKv.second;

        bool support = true;
        try {
            support = modTree.get<bool>("support", true);
        } catch (...) {
            // property_tree 对 bool 解析不稳定时，回退为字符串解析
            bool b = true;
            const std::string sv = modTree.get<std::string>("support", "true");
            if (try_parse_bool(sv, b)) {
                support = b;
            } else {
                support = true;
            }
        }

        // config：property_tree 表达空数组时会是“没有子节点”，这里强制输出 []
        std::string configJson = "[]";
        try {
            const auto& cfgNode = modTree.get_child("config");
            if (cfgNode.empty()) {
                configJson = "[]";
            } else if (is_ptree_array(cfgNode)) {
                configJson = ptree_to_json(cfgNode);
            } else {
                // 兼容 config 被写成对象/标量的异常情况：包成数组
                configJson = "[" + ptree_to_json(cfgNode) + "]";
            }
        } catch (...) {
            configJson = "[]";
        }

        if (!firstModule) {
            oss << ",";
        }
        firstModule = false;

        oss << "\"" << escapeJsonString(modName) << "\":{";
        oss << "\"support\":" << (support ? "true" : "false") << ",";
        oss << "\"config\":" << configJson;
        oss << "}";
    }
    oss << "}";

    oss << "}";
    return oss.str();
}

// 执行一次同步 HTTP POST 上报
void send_capabilities_once()
{
    auto& s = settings::Settings::instance();
    const std::string host = s.getCapabilitiesReportHost();
    const std::uint16_t port = s.getCapabilitiesReportPort();
    const std::string target = s.getCapabilitiesReportUrl();

    try {
        const std::string body = build_capability_payload_json();

        // LOG_INFO(
        //     "能力上报: host={}, port={}, target={}, body={}",
        //     host,
        //     port,
        //     target,
        //     body
        // );

        boost::asio::io_context ioc;
        tcp::resolver resolver(ioc);
        beast::tcp_stream stream(ioc);

        auto const results = resolver.resolve(host, std::to_string(port));
        stream.connect(results);

        http::request<http::string_body> req{http::verb::post, target, 11};
        req.set(http::field::host, host);
        req.set(http::field::user_agent, BOOST_BEAST_VERSION_STRING);
        req.set(http::field::content_type, "application/json");
        req.body() = body;
        req.prepare_payload();

        http::write(stream, req);

        beast::flat_buffer buffer;
        http::response<http::string_body> res;
        http::read(stream, buffer, res);

        // LOG_INFO(
        //     "能力上报响应: status={}, body={}",
        //     static_cast<unsigned>(res.result_int()),
        //     res.body()
        // );

        beast::error_code ec;
        stream.socket().shutdown(tcp::socket::shutdown_both, ec);
        if (ec && ec != beast::errc::not_connected) {
            LOG_WARN("能力上报连接关闭时出现非致命错误: {}", ec.message());
        }
    } catch (const std::exception& e) {
        LOG_ERROR("能力上报失败: {}", e.what());
    } catch (...) {
        LOG_ERROR("能力上报时出现未知异常");
    }
}
}  // namespace

void startCapabilitiesReporter()
{
    // 启动一个后台线程，按配置周期性上报
    std::thread([]() {
        auto& s = settings::Settings::instance();
        const auto interval_ms = s.getCapabilitiesReportIntervalMs();
        const int max_times = s.getCapabilitiesReportMaxTimes();

        LOG_INFO(
            "能力上报线程启动: interval_ms={}, max_times={}",
            interval_ms,
            max_times
        );

        // 防止配置为 0 导致忙等
        const auto sleep_duration = std::chrono::milliseconds(
            interval_ms == 0 ? 1000 : interval_ms
        );

        int count = 0;
        while (max_times < 0 || count < max_times) {
            send_capabilities_once();
            ++count;
            std::this_thread::sleep_for(sleep_duration);
        }

        LOG_INFO("能力上报线程结束，总上报次数={}", count);
    }).detach();
}

