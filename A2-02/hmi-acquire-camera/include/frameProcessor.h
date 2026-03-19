#pragma once
#include <algorithm>
#include <atomic>
#include <boost/asio.hpp>
#include <boost/asio/thread_pool.hpp>
#include <boost/filesystem.hpp>
#include <boost/thread.hpp>
#include <condition_variable>
#include <iomanip>
#include <mutex>
#include <opencv4/opencv2/core.hpp>
#include <opencv4/opencv2/opencv.hpp>
#include <queue>
#include <random>
#include <string>
#include <thread>
#include <vector>

#include "framePair.h"
#include "logger.h"
#include "websocketServer.h"

struct ColorFormatHandler
{
    int cv_type;
    int conversion_code;
    bool is_grayscale;
};

static const std::unordered_map<std::string, ColorFormatHandler> format_map = {
    {"Y8", {CV_8UC1, -1, true}},
    {"RGB8", {CV_8UC3, cv::COLOR_RGB2BGR, false}},
    {"BGR8", {CV_8UC3, cv::COLOR_BGR2RGB, false}},
    {"RGBA8", {CV_8UC4, cv::COLOR_RGBA2BGRA, false}},
    {"BGRA8", {CV_8UC4, cv::COLOR_BGRA2RGBA, false}},
    {"YUYV", {CV_8UC2, cv::COLOR_YUV2BGR_YUYV, false}}};

static const std::unordered_map<std::string, std::string> special_paths = {
    {"head", "/dev/shm/jpg/d455_1/color/image_raw"},
    {"thorax", "/dev/shm/jpg/d455_2/color/image_raw"},
    {"hand_left", "/dev/shm/jpg/d405_1/color/image_rect_raw"},
    {"hand_right", "/dev/shm/jpg/d405_2/color/image_rect_raw"}};

class FrameProcessor
{
public:
    FrameProcessor(const std::string& cameraId);
    ~FrameProcessor();

    // 启用/关闭磁盘保存
    void enableSave() { save_enabled_ = true; }
    void disableSave() { save_enabled_ = false; }

    // 启用/关闭实时预览（WebSocket 推流）
    void enablePreview() { preview_enabled_ = true; }
    void disablePreview() { preview_enabled_ = false; }

    // 设置保存根路径（例如前端传来的目录），每个相机实际目录在此基础上追加 camera.name
    void setSaveRootPath(const std::string& root) { save_root_path_ = root; }

    // 线程池成员
    std::shared_ptr<boost::asio::thread_pool> _thread_pool = nullptr;

    // 设置WebSocket服务器
    void setWebSocketServer(WebSocketServer* ws_server) { ws_server_ = ws_server; }

    // 启动处理
    void start();
    void stop();
    void processFrames(rs2::frameset frames, const camera& camera);

private:
    std::string _camera_id;
    // 功能开关：是否保存/是否预览
    std::atomic<bool> save_enabled_{false};
    std::atomic<bool> preview_enabled_{false};
    // 保存根路径（不含 camera/name 子目录）
    std::string save_root_path_;

    std::mutex _mutex;
    std::condition_variable _cv;
    std::queue<FramePair> _frame_queue;
    std::thread _processing_thread;
    std::atomic<bool> _running;
    std::atomic<size_t> _queue_size_warning_threshold{1000};  // 队列大小预警阈值
    std::function<void(size_t)> _queue_full_callback;         // 队列过满时的回调
    WebSocketServer* ws_server_ = nullptr;                    // WebSocket服务器指针

    // 处理stop信号，flush所有缓冲帧
    void flush();

    // 处理线程的主函数
    void processingThread();
    // 处理单个帧对
    void processFramePair(const FramePair& frames);
    std::string getCurrentTimeStamp() const;
    void saveColorFrame(rs2::frame color_frame, const std::string& timestamp, const camera& camera);
    void saveDepthFrame(rs2::frame depth_frame, const std::string& timestamp, const camera& camera);
    void limitImagesInDirectory(std::string path, int limit = 20);
    void saveImageWithLimit(
        const std::string& dir,
        const std::string& timestamp,
        const cv::Mat& image,
        bool isLimit,
        std::string type
    );
};