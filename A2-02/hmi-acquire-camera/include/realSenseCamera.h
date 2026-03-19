#pragma once
#define BOOST_BIND_GLOBAL_PLACEHOLDERS
#include <atomic>
#include <boost/asio/io_service.hpp>
#include <boost/bind/bind.hpp>
#include <boost/property_tree/json_parser.hpp>
#include <boost/property_tree/ptree.hpp>
#include <boost/thread.hpp>
#include <chrono>
#include <ctime>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <opencv4/opencv2/core.hpp>
#include <opencv4/opencv2/opencv.hpp>
#include <sstream>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <vector>

#include "frameProcessor.h"
#include "logger.h"
const std::string CAMERA_PATH = "/data/hmi/hmi-acquire-camera/camera.json";

class RealSenseCamera
{
public:
    RealSenseCamera(boost::asio::io_context& io_context)
        : running(false), initCamera(false), io_context_(io_context)
    {
        // readConfig(CAMERA_PATH);
    }
    void setWebSocketServer(WebSocketServer* ws_server) { ws_server_ = ws_server; }
    // 数据保存模块：start/stop 只控制是否写盘，不影响采集线程
    void start(const std::string& path);
    void stop();

    // 实时预览模块（WebSocket），与保存独立
    void enableSpecialPath(const std::string& camera_name);
    void disableSpecialPath();

    // 关闭摄像头（停止采集线程和 pipeline）
    void stopCameraThread();
    void resetCamera();

private:
    // 读取配置文件数据，放到cameras结构体中
    void readConfig(const std::string& path);
    // 在单独线程中启动摄像头
    void startCameraThread(const camera& camera);
    // 停止采集线程和处理器（不负责停止 pipeline）
    void stopProcessingThreads();
    void initializeCameras(bool reset = false);
    void hardwareResetCamera();

    // 处理每一帧数据
    void processCamera(const camera& camera);
    static std::unordered_map<std::string, rs2_format> initColorTypes()
    {
        return {
            {"RGB8", RS2_FORMAT_RGB8},
            {"BGR8", RS2_FORMAT_BGR8},
            {"RGBA8", RS2_FORMAT_RGBA8},
            {"BGRA8", RS2_FORMAT_BGRA8},
            {"YUYV", RS2_FORMAT_YUYV},
            {"Y8", RS2_FORMAT_Y8},
        };
    }

private:
    std::vector<boost::thread> threads;
    std::vector<boost::thread> camera_threads;
    std::atomic<int> threads_completed{0};
    std::atomic<bool> initCamera;
    std::atomic<bool> running;
    std::vector<camera> cameras;
    boost::asio::io_context& io_context_;
    WebSocketServer* ws_server_ = nullptr;
    std::unordered_map<std::string, std::shared_ptr<FrameProcessor>> processors;
    std::unordered_map<std::string, std::shared_ptr<rs2::pipeline>> pipelines;
    boost::thread manage_thread;
    const static inline std::unordered_map<std::string, rs2_format> color_types = initColorTypes();
};