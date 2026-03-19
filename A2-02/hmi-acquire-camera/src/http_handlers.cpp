#include "http_handlers.h"

#include <atomic>
#include <boost/asio.hpp>
#include <boost/property_tree/json_parser.hpp>
#include <fstream>
#include <sstream>

#include "logger.h"
#include "realSenseCamera.h"
#include "settings.h"
#include "websocketServer.h"

using boost::asio::ip::tcp;
namespace beast = boost::beast;
namespace http = beast::http;

// 这些全局对象在 socket.cpp 中定义，这里以 extern 声明以便在处理逻辑中使用
extern boost::asio::io_context io_context;
extern RealSenseCamera realCamera;
extern WebSocketServer ws_server;

namespace hmi_http
{
// 采集状态：防止连续开始采集，必须先结束再开始
static std::atomic<bool> g_collecting{false};

// ---------------- 错误码规范（参考 Python 版 ErrorCodes）----------------
//
// 生成规则：
//   (main_module << 24) | (sub_module << 20) | err_code
//
// main_module: 主模块号（当前 handler 固定为 0x7）
// sub_module : 子模块号（当前统一使用 0x1 表示采集/相机子模块）
// err_code   : 具体错误码（低 20 bit）

constexpr std::uint32_t MAIN_MODULE = 0x7;
constexpr std::uint32_t SUB_MODULE_RECORD = 0x1;  // 采集 / 相机子模块

constexpr std::uint32_t
make_error_code(std::uint32_t main_module, std::uint32_t sub_module, std::uint32_t err_code)
{
    return (main_module << 24) | (sub_module << 20) | err_code;
}

// 具体错误码定义（按功能分类）
// 通用 / 协议错误
constexpr std::uint32_t ERR_INVALID_JSON = make_error_code(MAIN_MODULE, SUB_MODULE_RECORD, 1);
constexpr std::uint32_t ERR_INVALID_PARAM = make_error_code(MAIN_MODULE, SUB_MODULE_RECORD, 2);
constexpr std::uint32_t ERR_ROUTE_NOT_FOUND = make_error_code(MAIN_MODULE, SUB_MODULE_RECORD, 3);

// 采集相关
constexpr std::uint32_t ERR_COLLECT_ALREADY_RUNNING =
    make_error_code(MAIN_MODULE, SUB_MODULE_RECORD, 10);
constexpr std::uint32_t ERR_COLLECT_START_FAILED =
    make_error_code(MAIN_MODULE, SUB_MODULE_RECORD, 11);
constexpr std::uint32_t ERR_COLLECT_OVER_FAILED =
    make_error_code(MAIN_MODULE, SUB_MODULE_RECORD, 12);

// 相机重启相关
constexpr std::uint32_t ERR_CAMERA_UNSUPPORTED_ACTION =
    make_error_code(MAIN_MODULE, SUB_MODULE_RECORD, 20);
constexpr std::uint32_t ERR_CAMERA_RESTART_IN_COLLECT =
    make_error_code(MAIN_MODULE, SUB_MODULE_RECORD, 21);
constexpr std::uint32_t ERR_CAMERA_RESTART_FAILED =
    make_error_code(MAIN_MODULE, SUB_MODULE_RECORD, 22);

// 预览相关
constexpr std::uint32_t ERR_PREVIEW_UNSUPPORTED_ACTION =
    make_error_code(MAIN_MODULE, SUB_MODULE_RECORD, 30);
constexpr std::uint32_t ERR_PREVIEW_FAILED = make_error_code(MAIN_MODULE, SUB_MODULE_RECORD, 31);

// 简单转义 JSON 字符串中的特殊字符（当前 message 只包含英文，可适当简化）
static std::string escapeJsonString(const std::string& input)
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
            default: ss << c; break;
        }
    }
    return ss.str();
}

// 构造完整响应 JSON，保证顶层 code 为数字类型
std::string makeResponseJson(
    std::uint32_t code,
    const std::string& message,
    const boost::property_tree::ptree* data = nullptr
)
{
    std::ostringstream oss;
    oss << "{\"code\":" << code << ",\"message\":\"" << escapeJsonString(message) << "\",\"data\":";

    if (data) {
        // 使用 property_tree 仅序列化 data 部分
        std::ostringstream data_stream;
        boost::property_tree::write_json(data_stream, *data, false);
        std::string data_json = data_stream.str();

        // 去掉结尾多余的换行、回车和空格
        while (!data_json.empty()
               && (data_json.back() == '\n' || data_json.back() == '\r' || data_json.back() == ' ')
        ) {
            data_json.pop_back();
        }

        oss << data_json;
    } else {
        oss << "{}";
    }

    oss << "}";
    return oss.str();
}

http::response<http::string_body> handle_request(http::request<http::string_body>&& req)
{
    using boost::property_tree::ptree;

    const auto method = req.method();
    const std::string target = std::string(req.target());
    auto& settings = settings::Settings::instance();
    const std::string base_url = settings.getBaseUrl();

    LOG_INFO("HTTP 请求: method={}, target={}", req.method_string().to_string(), target);

    // 健康检测：GET {base_url}health_check
    if (method == http::verb::get && target == base_url + "health_check") {
        ptree data;

        // 显式构造健康检查需要返回的关键配置信息，避免依赖内部 ptree 结构
        const auto& cfg = settings.getConfig();
        data.put("handlerName", cfg.get<std::string>("handlerName", "hmi-acquire-camera"));
        data.put("host", settings.getHost());
        data.put("port", settings.getHttpPort());
        data.put("baseUrl", settings.getBaseUrl());
        data.put("wsPort", settings.getWsPort());
        data.put("wsBaseUrl", settings.getWsBaseUrl());
        data.put_child("modules", settings.getModules());

        std::string json = makeResponseJson(0, "", &data);

        http::response<http::string_body> res{http::status::ok, req.version()};
        res.set(http::field::content_type, "application/json");
        res.keep_alive(req.keep_alive());
        res.body() = std::move(json);
        res.prepare_payload();
        return res;
    }

    // 非 GET 的接口，统一按 JSON 解析 body
    ptree req_json;
    if (!req.body().empty()) {
        try {
            std::istringstream iss(req.body());
            boost::property_tree::read_json(iss, req_json);
        } catch (const std::exception& e) {
            LOG_ERROR("解析请求 JSON 失败: {}", e.what());
            std::string json = makeResponseJson(ERR_INVALID_JSON, "invalid json body");

            http::response<http::string_body> res{http::status::bad_request, req.version()};
            res.set(http::field::content_type, "application/json");
            res.keep_alive(false);
            res.body() = std::move(json);
            res.prepare_payload();
            return res;
        }
    }

    // 1.2 开始采集：POST {base_url}collect_start[/]
    if (method == http::verb::post
        && (target == base_url + "collect_start" || target == base_url + "collect_start/")) {
        try {
            auto episodeId = req_json.get<std::string>("episodeId", "");
            auto localPath = req_json.get<std::string>("localPath", "");
            if (localPath.empty()) {
                std::string json = makeResponseJson(ERR_INVALID_PARAM, "localPath is empty");

                http::response<http::string_body> res{http::status::bad_request, req.version()};
                res.set(http::field::content_type, "application/json");
                res.keep_alive(false);
                res.body() = std::move(json);
                res.prepare_payload();
                return res;
            }

            // 若当前已有采集中任务，则禁止再次开始
            bool expected = false;
            if (!g_collecting.compare_exchange_strong(expected, true)) {
                LOG_WARN(
                    "收到重复开始采集请求，本次被拒绝: episodeId={}, localPath={}",
                    episodeId,
                    localPath
                );
                std::string json =
                    makeResponseJson(ERR_COLLECT_ALREADY_RUNNING, "collect already running");

                http::response<http::string_body> res{http::status::conflict, req.version()};
                res.set(http::field::content_type, "application/json");
                res.keep_alive(false);
                res.body() = std::move(json);
                res.prepare_payload();
                return res;
            }

            LOG_INFO("开始采集: episodeId={}, localPath={}", episodeId, localPath);

            // 将具体采集操作投递到 io_context 中异步执行，HTTP 立刻返回
            io_context.post([localPath]() { realCamera.start(localPath); });

            std::string json = makeResponseJson(0, "");

            http::response<http::string_body> res{http::status::ok, req.version()};
            res.set(http::field::content_type, "application/json");
            res.keep_alive(req.keep_alive());
            res.body() = std::move(json);
            res.prepare_payload();
            return res;
        } catch (const std::exception& e) {
            LOG_ERROR("开始采集失败: {}", e.what());
            std::string json = makeResponseJson(ERR_COLLECT_START_FAILED, "collect_start failed");

            http::response<http::string_body> res{
                http::status::internal_server_error,
                req.version()};
            res.set(http::field::content_type, "application/json");
            res.keep_alive(false);
            res.body() = std::move(json);
            res.prepare_payload();
            return res;
        }
    }

    // 1.3 结束采集：POST {base_url}collect_over[/]
    if (method == http::verb::post
        && (target == base_url + "collect_over" || target == base_url + "collect_over/")) {
        try {
            auto episodeId = req_json.get<std::string>("episodeId", "");
            LOG_INFO("结束采集: episodeId={}", episodeId);

            // 标记采集结束（即使之前未处于采集中，也做一次容错）
            bool was_collecting = g_collecting.exchange(false);
            if (!was_collecting) {
                LOG_WARN("收到结束采集请求时并未处于采集中状态: episodeId={}", episodeId);
            }

            // 异步停止采集
            io_context.post([]() { realCamera.stop(); });

            std::string json = makeResponseJson(0, "");

            http::response<http::string_body> res{http::status::ok, req.version()};
            res.set(http::field::content_type, "application/json");
            res.keep_alive(req.keep_alive());
            res.body() = std::move(json);
            res.prepare_payload();
            return res;
        } catch (const std::exception& e) {
            LOG_ERROR("结束采集失败: {}", e.what());
            std::string json = makeResponseJson(ERR_COLLECT_OVER_FAILED, "collect_over failed");

            http::response<http::string_body> res{
                http::status::internal_server_error,
                req.version()};
            res.set(http::field::content_type, "application/json");
            res.keep_alive(false);
            res.body() = std::move(json);
            res.prepare_payload();
            return res;
        }
    }

    // 1.4 相机重启：POST {base_url}camera[/]
    if (method == http::verb::post
        && (target == base_url + "camera" || target == base_url + "camera/")) {
        try {
            auto action = req_json.get<std::string>("action", "");
            if (action != "restart") {
                std::string json =
                    makeResponseJson(ERR_CAMERA_UNSUPPORTED_ACTION, "unsupported action");

                http::response<http::string_body> res{http::status::bad_request, req.version()};
                res.set(http::field::content_type, "application/json");
                res.keep_alive(false);
                res.body() = std::move(json);
                res.prepare_payload();
                return res;
            }

            // 若当前存在采集中任务，则禁止重启相机，避免中途丢数据/状态混乱
            if (g_collecting.load()) {
                LOG_WARN("采集中收到相机重启请求，被拒绝");
                std::string json = makeResponseJson(
                    ERR_CAMERA_RESTART_IN_COLLECT,
                    "collect in progress, restart not allowed"
                );

                http::response<http::string_body> res{http::status::conflict, req.version()};
                res.set(http::field::content_type, "application/json");
                res.keep_alive(false);
                res.body() = std::move(json);
                res.prepare_payload();
                return res;
            }

            LOG_INFO("收到相机重启请求");

            // 同步重启相机：重启流程完成后再返回 HTTP 响应
            realCamera.resetCamera();

            std::string json = makeResponseJson(0, "");

            http::response<http::string_body> res{http::status::ok, req.version()};
            res.set(http::field::content_type, "application/json");
            res.keep_alive(req.keep_alive());
            res.body() = std::move(json);
            res.prepare_payload();
            return res;
        } catch (const std::exception& e) {
            LOG_ERROR("相机重启失败: {}", e.what());
            std::string json = makeResponseJson(ERR_CAMERA_RESTART_FAILED, "camera restart failed");

            http::response<http::string_body> res{
                http::status::internal_server_error,
                req.version()};
            res.set(http::field::content_type, "application/json");
            res.keep_alive(false);
            res.body() = std::move(json);
            res.prepare_payload();
            return res;
        }
    }

    // 1.5 相机预览：POST {base_url}media_preview[/]
    if (method == http::verb::post
        && (target == base_url + "media_preview" || target == base_url + "media_preview/")) {
        try {
            auto action = req_json.get<std::string>("action", "");
            if (action == "start") {
                LOG_INFO("收到预览开始请求");

                // 异步开启预览
                io_context.post([]() { realCamera.enableSpecialPath(""); });

                ptree data;
                std::string host = settings.getHost();
                data.put("wsIP", host);
                data.put("wsPort", settings.getWsPort());
                data.put("wsBaseUrl", settings.getWsBaseUrl());

                std::string json = makeResponseJson(0, "", &data);

                http::response<http::string_body> res{http::status::ok, req.version()};
                res.set(http::field::content_type, "application/json");
                res.keep_alive(req.keep_alive());
                res.body() = std::move(json);
                res.prepare_payload();
                return res;
            }

            if (action == "stop") {
                LOG_INFO("收到预览停止请求");

                // 异步关闭预览并清理 WebSocket 客户端
                io_context.post([]() {
                    realCamera.disableSpecialPath();
                    ws_server.disconnectClientsAndClearQueues();
                });

                std::string json = makeResponseJson(0, "");

                http::response<http::string_body> res{http::status::ok, req.version()};
                res.set(http::field::content_type, "application/json");
                res.keep_alive(req.keep_alive());
                res.body() = std::move(json);
                res.prepare_payload();
                return res;
            }

            std::string json =
                makeResponseJson(ERR_PREVIEW_UNSUPPORTED_ACTION, "unsupported action");

            http::response<http::string_body> res{http::status::bad_request, req.version()};
            res.set(http::field::content_type, "application/json");
            res.keep_alive(false);
            res.body() = std::move(json);
            res.prepare_payload();
            return res;
        } catch (const std::exception& e) {
            LOG_ERROR("相机预览控制失败: {}", e.what());
            std::string json = makeResponseJson(ERR_PREVIEW_FAILED, "media_preview failed");

            http::response<http::string_body> res{
                http::status::internal_server_error,
                req.version()};
            res.set(http::field::content_type, "application/json");
            res.keep_alive(false);
            res.body() = std::move(json);
            res.prepare_payload();
            return res;
        }
    }

    // 未识别的接口
    LOG_WARN("未识别的 HTTP 路径: {}", target);
    std::string json = makeResponseJson(ERR_ROUTE_NOT_FOUND, "not found");

    http::response<http::string_body> res{http::status::not_found, req.version()};
    res.set(http::field::content_type, "application/json");
    res.keep_alive(false);
    res.body() = std::move(json);
    res.prepare_payload();
    return res;
}

}  // namespace hmi_http
