#include "websocketServer.h"

#include <boost/property_tree/json_parser.hpp>
#include <boost/property_tree/ptree.hpp>
#include <chrono>
#include <sstream>

WebSocketServer::WebSocketServer(unsigned short port) : m_port(port)
{
    // 设置日志级别（关闭所有日志）
    m_server.clear_access_channels(websocketpp::log::alevel::all);

    // 启用 SO_REUSEADDR：程序退出后端口进入 TIME_WAIT，新进程可立即复用同一端口
    m_server.set_reuse_addr(true);

    // 设置回调
    m_server.set_open_handler([this](websocketpp::connection_hdl hdl) { this->onOpen(hdl); });

    m_server.set_close_handler([this](websocketpp::connection_hdl hdl) { this->onClose(hdl); });
}

WebSocketServer::~WebSocketServer()
{
    stop();
}

void WebSocketServer::start()
{
    if (m_running) {
        return;
    }

    try {
        // 允许 stop->start 重复使用
        m_stop_flag = false;

        // 设置监听端口（必须在init_asio()之后）
        m_server.listen(m_port);

        // 启动3个预处理线程（对应3个相机）
        // 预处理线程负责JPEG压缩、Base64编码和JSON消息构建
        for (int i = 0; i < 3; i++) {
            m_preprocess_threads.emplace_back([this]() { this->preprocessThreadFunc(); });
        }

        // 启动4个发送线程
        // 发送线程负责从客户端队列获取消息并发送到WebSocket客户端
        for (int i = 0; i < 4; i++) {
            m_send_threads.emplace_back([this]() { this->sendThreadFunc(); });
        }

        // 启动队列统计线程（每秒打印各队列剩余数据量）
        m_stats_thread = std::thread([this]() { this->statsThreadFunc(); });

        m_server.start_accept();
        m_running = true;
        LOG_INFO("WebSocket服务器已启动，监听端口: {}", m_port);
        LOG_INFO("已启动3个预处理线程和4个发送线程");
    } catch (const std::exception& e) {
        LOG_ERROR("启动WebSocket服务器失败: {}", e.what());
    }
}

void WebSocketServer::stop()
{
    if (!m_running) {
        return;
    }

    try {
        // 设置停止标志，通知所有线程退出
        m_stop_flag = true;
        m_queue_cv.notify_all();

        // 停止监听并关闭所有连接
        // 注意：这里与TCP服务共享io_context，不能调用 m_server.stop()（会停止共享io_context）
        try {
            m_server.stop_listening();
        } catch (const std::exception& e) {
            LOG_WARN("停止WebSocket监听失败: {}", e.what());
        }
        {
            std::lock_guard<std::mutex> lock(m_mutex);
            for (auto& [hdl, _] : m_client_queues) {
                try {
                    m_server.close(hdl, websocketpp::close::status::going_away, "server stop");
                } catch (const std::exception& e) {
                    LOG_WARN("关闭WebSocket连接失败: {}", e.what());
                }
            }
        }

        // 清空所有客户端队列中的消息
        {
            std::lock_guard<std::mutex> lock(m_mutex);
            for (auto& [hdl, client_queue] : m_client_queues) {
                std::lock_guard<std::mutex> client_lock(*client_queue.mutex);
                std::queue<std::string> empty_queue;
                std::swap(client_queue.messages, empty_queue);
            }
        }

        // 清空发送队列
        {
            std::lock_guard<std::mutex> lock(m_queue_mutex);
            std::queue<Message> empty_queue;
            std::swap(m_send_queue, empty_queue);
        }

        // 等待所有预处理线程结束
        for (auto& thread : m_preprocess_threads) {
            if (thread.joinable()) {
                thread.join();
            }
        }
        m_preprocess_threads.clear();

        // 等待所有发送线程结束
        for (auto& thread : m_send_threads) {
            if (thread.joinable()) {
                thread.join();
            }
        }
        m_send_threads.clear();

        // 等待队列统计线程结束
        if (m_stats_thread.joinable()) {
            m_stats_thread.join();
        }

        m_running = false;

        // 清空客户端队列
        {
            std::lock_guard<std::mutex> lock(m_mutex);
            m_client_queues.clear();
        }
        LOG_INFO("WebSocket服务器已停止");
    } catch (const std::exception& e) {
        LOG_ERROR("停止WebSocket服务器失败: {}", e.what());
    }
}

void WebSocketServer::setPort(unsigned short port)
{
    // 仅更新端口号，实际监听端口由 start() 中的 listen(m_port) 决定
    // 需要在 start() 之前调用，运行期间不支持热切换端口
    m_port = port;
}

void WebSocketServer::disconnectClientsAndClearQueues()
{
    try {
        // 关闭所有 WebSocket 客户端连接
        {
            std::lock_guard<std::mutex> lock(m_mutex);
            for (auto& [hdl, _] : m_client_queues) {
                try {
                    m_server.close(hdl, websocketpp::close::status::going_away, "stop_special");
                } catch (const std::exception& e) {
                    LOG_WARN("关闭WebSocket连接失败: {}", e.what());
                }
            }
            m_client_queues.clear();
        }

        // 清空待发送队列
        {
            std::lock_guard<std::mutex> lock(m_queue_mutex);
            std::queue<Message> empty_queue;
            std::swap(m_send_queue, empty_queue);
            m_queue_cv.notify_all();
        }
        LOG_INFO("WebSocket 已断开所有客户端并清空待发送数据");
    } catch (const std::exception& e) {
        LOG_ERROR("disconnectClientsAndClearQueues 失败: {}", e.what());
    }
}

void WebSocketServer::onOpen(websocketpp::connection_hdl hdl)
{
    // 新客户端连接时，创建独立的客户端队列
    std::lock_guard<std::mutex> lock(m_mutex);
    m_client_queues[hdl] = ClientQueue();
    LOG_INFO("WebSocket客户端已连接，当前连接数: {}", m_client_queues.size());
}

void WebSocketServer::onClose(websocketpp::connection_hdl hdl)
{
    // 客户端断开时，删除其队列
    {
        std::lock_guard<std::mutex> lock(m_mutex);
        auto it = m_client_queues.find(hdl);
        if (it != m_client_queues.end()) {
            // 清空该客户端队列中的消息
            std::lock_guard<std::mutex> client_lock(*it->second.mutex);
            std::queue<std::string> empty_queue;
            std::swap(it->second.messages, empty_queue);
            m_client_queues.erase(it);
        }
    }
    LOG_INFO("WebSocket客户端断开连接，当前连接数: {}", m_client_queues.size());
}

void WebSocketServer::sendFrame(
    const std::string& cameraName,
    const std::string& type,
    const std::string& timestamp,
    const cv::Mat& image
)
{
    try {
        // 检查是否有客户端连接，没有则直接返回
        {
            std::lock_guard<std::mutex> lock(m_mutex);
            if (m_client_queues.empty()) {
                return;
            }
        }

        // 只克隆数据，不压缩，快速返回
        // 这样相机采集线程不会被阻塞，保证实时性
        Message msg;
        msg.cameraName = cameraName;
        msg.type = type;
        msg.timestamp = timestamp;
        msg.image = image.clone();

        // 入队（带长度限制）
        // 队列满时丢弃新帧，防止内存无限增长
        std::lock_guard<std::mutex> lock(m_queue_mutex);
        if (m_send_queue.size() < 200) {
            m_send_queue.push(std::move(msg));
            m_queue_cv.notify_one();
            m_frames_enqueued_since_last_stats++;
        } else {
            // 队列满，丢弃旧帧
            // 静态原子计数器，每丢弃100帧记录一次日志
            static std::atomic<int> drop_count{0};
            if (++drop_count % 100 == 0) {
                LOG_WARN("WebSocket发送队列已满，已丢弃 {} 帧", drop_count.load());
            }
        }
    } catch (const std::exception& e) {
        LOG_ERROR("发送帧数据失败: {}", e.what());
    }
}

void WebSocketServer::preprocessThreadFunc()
{
    // 预处理线程从队列获取图像数据，进行压缩编码后分发到各客户端队列
    // 多个预处理线程并发工作，提高吞吐量
    while (!m_stop_flag) {
        Message msg;
        {
            // 等待队列有数据或停止信号
            std::unique_lock<std::mutex> lock(m_queue_mutex);
            m_queue_cv.wait(lock, [this]() { return !m_send_queue.empty() || m_stop_flag; });
            if (m_stop_flag && m_send_queue.empty()) break;
            msg = std::move(m_send_queue.front());
            m_send_queue.pop();
        }

        try {
            // 压缩和编码（耗时操作，在预处理线程中执行，不阻塞相机线程）
            std::vector<uint8_t> jpeg_data;
            std::vector<int> params = {cv::IMWRITE_JPEG_QUALITY, 60};  // 降低质量提高速度
            cv::imencode(".jpg", msg.image, jpeg_data, params);

            // Base64编码（使用websocketpp自带的实现，高效）
            std::string base64_data =
                websocketpp::base64_encode(jpeg_data.data(), jpeg_data.size());

            // 构建JSON消息
            std::string json_msg = createJsonMessage(
                msg.type,
                msg.cameraName,
                msg.timestamp,
                msg.image.cols,
                msg.image.rows,
                base64_data
            );

            // 分发到各个客户端队列
            // 每个客户端有独立的队列，互不影响
            std::lock_guard<std::mutex> lock(m_mutex);
            for (auto& [hdl, client_queue] : m_client_queues) {
                std::lock_guard<std::mutex> client_lock(*client_queue.mutex);
                if (client_queue.messages.size() < client_queue.max_size) {
                    client_queue.messages.push(json_msg);
                }
                // 客户端队列满时丢弃旧帧，保证实时性
            }
            m_frames_preprocessed_since_last_stats++;
        } catch (const std::exception& e) {
            LOG_ERROR("预处理帧数据失败: {}", e.what());
        }
    }
}

void WebSocketServer::sendThreadFunc()
{
    // 发送线程从客户端队列获取消息并发送到WebSocket客户端
    // 多个发送线程并发发送，提高网络吞吐量
    while (!m_stop_flag) {
        // 获取需要发送的消息
        // 批量获取以减少锁竞争
        std::vector<std::pair<websocketpp::connection_hdl, std::string>> send_tasks;
        {
            std::lock_guard<std::mutex> lock(m_mutex);
            for (auto it = m_client_queues.begin(); it != m_client_queues.end();) {
                auto& [hdl, client_queue] = *it;
                std::lock_guard<std::mutex> client_lock(*client_queue.mutex);
                if (!client_queue.messages.empty()) {
                    send_tasks.emplace_back(hdl, client_queue.messages.front());
                    client_queue.messages.pop();
                }
                ++it;
            }
        }

        // 发送（无锁）
        // 发送操作在锁外执行，减少锁持有时间
        for (auto& [hdl, msg] : send_tasks) {
            try {
                m_server.send(hdl, msg, websocketpp::frame::opcode::text);
                m_frames_sent_since_last_stats++;
            } catch (const websocketpp::exception& e) {
                // 发送失败时，移除客户端连接
                std::lock_guard<std::mutex> lock(m_mutex);
                m_client_queues.erase(hdl);
                LOG_WARN("发送消息失败，移除客户端: {}", e.what());
            }
        }

        // 短暂休眠，避免CPU空转
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
    }
}

void WebSocketServer::statsThreadFunc()
{
    // 每秒打印：队列剩余 + 本秒吞吐（相机入队/预处理完成/WS发出），便于判断卡顿原因
    while (!m_stop_flag) {
        std::this_thread::sleep_for(std::chrono::seconds(1));
        if (m_stop_flag) {
            break;
        }

        size_t send_queue_size = 0;
        size_t client_count = 0;
        std::vector<size_t> client_queue_sizes;

        {
            std::lock_guard<std::mutex> lock(m_queue_mutex);
            send_queue_size = m_send_queue.size();
        }
        {
            std::lock_guard<std::mutex> lock(m_mutex);
            client_count = m_client_queues.size();
            client_queue_sizes.reserve(client_count);
            for (auto& [hdl, client_queue] : m_client_queues) {
                std::lock_guard<std::mutex> client_lock(*client_queue.mutex);
                client_queue_sizes.push_back(client_queue.messages.size());
            }
        }

        uint64_t enqueued = m_frames_enqueued_since_last_stats.exchange(0);
        uint64_t preprocessed = m_frames_preprocessed_since_last_stats.exchange(0);
        uint64_t sent = m_frames_sent_since_last_stats.exchange(0);

        // // 队列状态
        // std::string msg = "WebSocket 队列: 发送队列剩余=" + std::to_string(send_queue_size)
        //                  + ", 客户端数=" + std::to_string(client_count);
        // for (size_t i = 0; i < client_queue_sizes.size(); ++i) {
        //     msg += ", 客户端[" + std::to_string(i) + "]剩余=" + std::to_string(client_queue_sizes[i]);
        // }
        // // 本秒吞吐：相机入队 / 预处理完成 / WebSocket 发出（任一明显偏低则对应环节是瓶颈）
        // msg += " | 本秒: 相机入队=" + std::to_string(enqueued) + " 预处理=" + std::to_string(preprocessed)
        //        + " 发出=" + std::to_string(sent);
        // LOG_INFO("{}", msg);
    }
}

std::string WebSocketServer::createJsonMessage(
    const std::string& type,
    const std::string& camera,
    const std::string& timestamp,
    int width,
    int height,
    const std::string& base64_data
)
{
    // 使用 Boost.PropertyTree 构建 JSON 消息
    // 格式:
    // {"code":0,"msg":"成功","data":{"type":"color","camera":"head","timestamp":"...","width":640,"height":480,"data":"..."}}
    boost::property_tree::ptree root;
    root.put("code", 0);
    root.put("msg", "成功");

    boost::property_tree::ptree data;
    data.put("type", type);
    data.put("camera", camera);
    data.put("timestamp", timestamp);
    data.put("width", width);
    data.put("height", height);
    data.put("data", base64_data);

    root.add_child("data", data);

    // 序列化为 JSON 字符串
    std::ostringstream oss;
    boost::property_tree::write_json(oss, root, false);
    return oss.str();
}

void WebSocketServer::set_io_context(boost::asio::io_context* io_ctx)
{
    // 将外部 io_context 传递给 WebSocket 服务器
    m_server.init_asio(io_ctx);
}

boost::asio::io_service& WebSocketServer::get_io_service()
{
    return m_server.get_io_service();
}
