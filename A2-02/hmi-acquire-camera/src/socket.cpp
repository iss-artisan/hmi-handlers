#include "socket.h"

#include <boost/beast/core.hpp>
#include <boost/beast/http.hpp>
#include <boost/beast/version.hpp>

#include "capabilitiesReporter.h"
#include "http_handlers.h"
#include "settings.h"

using boost::asio::ip::tcp;
namespace beast = boost::beast;
namespace http = beast::http;

// 全局 IO 上下文 & 保活
boost::asio::io_context io_context;
boost::asio::executor_work_guard<boost::asio::io_context::executor_type> work_guard =
    boost::asio::make_work_guard(io_context);

// 全局相机与 WebSocketServer 实例
RealSenseCamera realCamera = RealSenseCamera(io_context);
WebSocketServer ws_server(0);

// 每个连接的会话：同步处理一个请求，然后关闭连接
static void do_session(tcp::socket socket)
{
    try {
        beast::tcp_stream stream(std::move(socket));

        beast::flat_buffer buffer;
        http::request<http::string_body> req;
        http::read(stream, buffer, req);

        auto res = hmi_http::handle_request(std::move(req));
        http::write(stream, res);

        beast::error_code ec;
        stream.socket().shutdown(tcp::socket::shutdown_send, ec);
    } catch (const std::exception& e) {
        LOG_ERROR("HTTP 会话处理异常: {}", e.what());
    }
}

void startServer()
{
    try {
        // 将外部 io_context 传递给 WebSocket 服务器
        ws_server.set_io_context(&io_context);
        ws_server.setPort(settings::Settings::instance().getWsPort());

        // 将WebSocket服务器注入到RealSenseCamera
        realCamera.setWebSocketServer(&ws_server);

        // WebSocket 服务常驻启动：只监听/维护线程，不代表一定推流
        ws_server.start();

        // 启动能力上报线程（向 collector-handler 定时上报能力信息）
        startCapabilitiesReporter();

        // 创建一个工作线程来运行 io_context（供相机/帧处理等使用）
        std::thread io_thread([&]() { io_context.run(); });
        io_thread.detach();  // 让线程在后台运行

        // HTTP 监听端口从配置中获取（基于 Boost.Beast 的同步会话）
        const auto http_port = settings::Settings::instance().getHttpPort();
        tcp::acceptor acceptor(io_context);
        acceptor.open(tcp::v4());
        acceptor.set_option(boost::asio::socket_base::reuse_address(true));
        acceptor.bind(tcp::endpoint(tcp::v4(), http_port));
        acceptor.listen();
        LOG_INFO("HTTP Server started on port {}", http_port);

        for (;;) {
            tcp::socket socket(io_context);
            acceptor.accept(socket);

            // 每个连接使用单独线程同步处理，业务逻辑本身通过 io_context 异步执行
            std::thread(&do_session, std::move(socket)).detach();
        }
    } catch (const std::exception& e) {
        LOG_ERROR("Server initialization error: {}", e.what());
    } catch (...) {
        LOG_ERROR("Unknown exception in server initialization");
    }
}