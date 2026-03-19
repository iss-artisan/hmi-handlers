#pragma once
#define BOOST_BIND_GLOBAL_PLACEHOLDERS
#include <atomic>
#include <cstdint>
#include <boost/property_tree/json_parser.hpp>
#include <boost/property_tree/ptree.hpp>
#include <condition_variable>
#include <map>
#include <memory>
#include <mutex>
#include <opencv4/opencv2/opencv.hpp>
#include <queue>
#include <set>
#include <string>
#include <thread>
#include <vector>
#include <websocketpp/base64/base64.hpp>
#include <websocketpp/config/asio_no_tls.hpp>
#include <websocketpp/server.hpp>

#include "logger.h"

typedef websocketpp::server<websocketpp::config::asio> server;

class WebSocketServer
{
public:
    WebSocketServer(unsigned short port);
    ~WebSocketServer();

    void start();
    void stop();

    // 运行前动态更新监听端口（需在 start() 之前调用）
    void setPort(unsigned short port);

    // stop_special 专用：仅关闭所有客户端连接并清空待发送队列，不停止服务器（相机继续运行）
    void disconnectClientsAndClearQueues();

    // 设置外部 io_context（与 RealSenseCamera 共享）
    void set_io_context(boost::asio::io_context* io_ctx);

    // 获取内部 io_service 的引用
    boost::asio::io_service& get_io_service();

    // 发送帧数据（线程安全）
    void sendFrame(
        const std::string& cameraName,
        const std::string& type,
        const std::string& timestamp,
        const cv::Mat& image
    );

private:
    // 消息结构
    struct Message
    {
        std::string cameraName;
        std::string type;
        std::string timestamp;
        cv::Mat image;
    };

    // //
    // 二进制消息格式：[相机名长度(2字节)][相机名][类型长度(2字节)][类型][时间戳长度(2字节)][时间戳][宽度(4字节)][高度(4字节)][JPEG数据]
    // struct BinaryMessage
    // {
    //     uint16_t cameraNameLen;
    //     std::string cameraName;
    //     uint16_t typeLen;
    //     std::string type;
    //     uint16_t timestampLen;
    //     std::string timestamp;
    //     uint32_t width;
    //     uint32_t height;
    //     std::vector<uint8_t> jpegData;

    //     // 序列化为二进制数据
    //     std::vector<uint8_t> serialize() const
    //     {
    //         std::vector<uint8_t> buffer;

    //         // 写入相机名
    //         cameraNameLen = htons(cameraNameLen);
    //         buffer.insert(buffer.end(), reinterpret_cast<const uint8_t*>(&cameraNameLen),
    //         reinterpret_cast<const uint8_t*>(&cameraNameLen) + 2);

    //         // 写入相机名
    //         buffer.insert(buffer.end(), cameraName.begin(), cameraName.end());

    //         // 写入类型
    //         typeLen = htons(typeLen);
    //         buffer.insert(buffer.end(), reinterpret_cast<const uint8_t*>(&typeLen),
    //         reinterpret_cast<const uint8_t*>(&typeLen) + 2);

    //         // 写入类型
    //         buffer.insert(buffer.end(), type.begin(), type.end());

    //         // 写入时间戳
    //         timestampLen = htons(timestampLen);
    //         buffer.insert(buffer.end(), reinterpret_cast<const uint8_t*>(&timestampLen),
    //         reinterpret_cast<const uint8_t*>(&timestampLen) + 2);

    //         // 写入时间戳
    //         buffer.insert(buffer.end(), timestamp.begin(), timestamp.end());

    //         // 写入宽度和高度
    //         uint32_t width_be = htonl(width);
    //         uint32_t height_be = htonl(height);
    //         buffer.insert(buffer.end(), reinterpret_cast<const uint8_t*>(&width_be),
    //         reinterpret_cast<const uint8_t*>(&width_be) + 4); buffer.insert(buffer.end(),
    //         reinterpret_cast<const uint8_t*>(&height_be), reinterpret_cast<const
    //         uint8_t*>(&height_be) + 4);

    //         // 写入JPEG数据
    //         buffer.insert(buffer.end(), jpegData.begin(), jpegData.end());

    //         return buffer;
    //     }
    // };

    // 客户端队列（使用指针避免mutex的拷贝问题）
    struct ClientQueue
    {
        std::queue<std::string> messages;
        std::unique_ptr<std::mutex> mutex;
        size_t max_size = 50;

        ClientQueue() : mutex(std::make_unique<std::mutex>()) {}
    };

    static std::string createJsonMessage(
        const std::string& type,
        const std::string& camera,
        const std::string& timestamp,
        int width,
        int height,
        const std::string& base64_data
    );

    void onOpen(websocketpp::connection_hdl hdl);
    void onClose(websocketpp::connection_hdl hdl);

    // 预处理线程函数
    void preprocessThreadFunc();
    // 发送线程函数
    void sendThreadFunc();
    // 队列统计线程函数（每秒打印各队列剩余数据量）
    void statsThreadFunc();

    server m_server;
    server::connection_ptr m_con;
    std::map<websocketpp::connection_hdl, ClientQueue, std::owner_less<websocketpp::connection_hdl>>
        m_client_queues;

    std::mutex m_mutex;
    std::mutex m_queue_mutex;
    std::condition_variable m_queue_cv;

    std::queue<Message> m_send_queue;
    std::vector<std::thread> m_send_threads;
    std::vector<std::thread> m_preprocess_threads;
    std::thread m_stats_thread;

    std::atomic<bool> m_stop_flag{false};

    // 每秒吞吐统计（由 stats 线程每秒读并清零，用于判断瓶颈：相机 / 预处理 / 发送）
    std::atomic<uint64_t> m_frames_enqueued_since_last_stats{0};   // 本秒相机入队帧数
    std::atomic<uint64_t> m_frames_preprocessed_since_last_stats{0};  // 本秒预处理完成帧数
    std::atomic<uint64_t> m_frames_sent_since_last_stats{0};      // 本秒 WebSocket 发出帧数

    unsigned short m_port;
    bool m_running = false;
};
