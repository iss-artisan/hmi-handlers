#include "realSenseCamera.h"
using namespace cv;
void RealSenseCamera::start(const std::string& path)
{
    // 确保摄像头 pipeline 与采集线程已启动（若已启动则直接返回）
    initializeCameras();
    LOG_INFO("Enable save to path: {}", path);
    for (auto& camera : cameras) {
        if (pipelines.find(camera.sn) == pipelines.end()) {
            LOG_WARN("相机 {} 未成功启动，跳过保存配置", camera.sn);
            continue;
        }
        // 为每个相机创建或复用 FrameProcessor
        auto it = processors.find(camera.sn);
        if (it == processors.end()) {
            auto processor = std::make_shared<FrameProcessor>(camera.sn);
            processor->setWebSocketServer(ws_server_);
            processor->start();  // 启动处理线程
            processors.emplace(camera.sn, processor);
            threads.emplace_back(boost::thread(&RealSenseCamera::processCamera, this, camera));
            it = processors.find(camera.sn);
        }
        // 配置保存根路径并开启保存功能
        it->second->setSaveRootPath(path);
        it->second->enableSave();
    }
}

void RealSenseCamera::stop()
{
    // stop 仅关闭保存功能，不停止采集与预览
    LOG_INFO("Disable save for all cameras");
    for (auto& [sn, processor] : processors) {
        processor->disableSave();
    }
}

// 读取配置文件数据，放到cameras结构体中
void RealSenseCamera::readConfig(const std::string& path)
{
    LOG_INFO("Reading config from: {}", path);
    std::ifstream configFile(path);
    if (!configFile.is_open()) {
        LOG_ERROR("Failed to open config file: {}", path);
        return;
    }
    try {
        boost::property_tree::ptree pt;
        boost::property_tree::read_json(configFile, pt);
        // 获取实际连接的设备列表
        rs2::context ctx;
        rs2::device_list devices = ctx.query_devices();
        std::unordered_set<std::string> connected_sns;
        for (const auto& dev : devices) {
            connected_sns.insert(dev.get_info(RS2_CAMERA_INFO_SERIAL_NUMBER));
        }
        for (const auto& entry : pt) {
            const std::string& name = entry.first;
            const boost::property_tree::ptree& cameraConfig = entry.second;
            std::string sn = cameraConfig.get<std::string>("SN");
            if (sn == "none" || sn == "") {
                LOG_WARN("Camera: {} SN: {} is not configured", name, sn);
                continue;
            }

            // 检查 SN 是否在连接的设备列表中
            if (connected_sns.find(sn) == connected_sns.end()) {
                LOG_WARN("Camera: {} SN: {} is not connected", name, sn);
                continue;
            }

            camera cam;
            cam.name = name;
            cam.sn = sn;
            cam.fps = cameraConfig.get<int>("fps", 0);

            // 读取color配置
            auto colorConfig = cameraConfig.get_child("color");
            cam.color.width = colorConfig.get<int>("width", 0);
            cam.color.height = colorConfig.get<int>("height", 0);
            cam.color.format = colorConfig.get<std::string>("format", "none");

            // 判断颜色流是否正确
            if (color_types.find(cam.color.format) == color_types.end()) {
                cam.color.format = "none";
                LOG_WARN("Camera: {} color format: {} is not supported", name, cam.color.format);
            }

            // 读取depth配置
            auto depthConfig = cameraConfig.get_child("depth");
            cam.depth.width = depthConfig.get<int>("width", 0);
            cam.depth.height = depthConfig.get<int>("height", 0);
            cam.depth.format = depthConfig.get<std::string>("format", "none");

            // 判断深度流是否正确
            if (cam.depth.format != "Z16") {
                cam.depth.format = "none";
                LOG_WARN("Camera: {} depth format: {} is not supported", name, cam.depth.format);
            }
            cameras.emplace_back(cam);
        }
    } catch (const boost::property_tree::json_parser::json_parser_error& e) {
        LOG_ERROR("Failed to parse config file: {}", path);
    }
}

// 处理每一帧数据
void RealSenseCamera::processCamera(const camera& camera)
{
    LOG_INFO("处理相机数据: {}", camera.sn);
    auto pipeline = pipelines[camera.sn];
    while (running) {
        try {
            boost::this_thread::interruption_point();
            auto frames = pipeline->wait_for_frames(103);  // 103毫秒内没有收到数据，抛出异常
            if (!running) {
                LOG_INFO("处理相机数据: {} 已停止", camera.sn);
                break;  // 再次检查运行状态
            }
            auto processor = processors[camera.sn];
            io_context_.post(boost::bind(&FrameProcessor::processFrames, processor, frames, camera)
            );
        } catch (const rs2::error& e) {
            LOG_ERROR("RealSense error occurred: {}", e.what());
            continue;
        } catch (const boost::thread_interrupted&) {
            LOG_INFO("线程被中断: {}", camera.sn);
            break;
        } catch (const std::exception& e) {
            LOG_ERROR("Error occurred: {}", e.what());
            continue;
        }
    }
}

// 开启实时预览（WebSocket）
void RealSenseCamera::enableSpecialPath(const std::string& camera_name)
{
    (void)camera_name;  // 兼容旧协议参数，当前预览默认作用于所有摄像头
    // 确保摄像头采集已启动
    initializeCameras();
    LOG_INFO("Enable preview (WebSocket) for all cameras");
    for (auto& camera : cameras) {
        if (pipelines.find(camera.sn) == pipelines.end()) {
            LOG_WARN("相机 {} 未成功启动，跳过预览", camera.sn);
            continue;
        }
        auto it = processors.find(camera.sn);
        if (it == processors.end()) {
            auto processor = std::make_shared<FrameProcessor>(camera.sn);
            processor->setWebSocketServer(ws_server_);
            processor->start();
            processors.emplace(camera.sn, processor);
            threads.emplace_back(boost::thread(&RealSenseCamera::processCamera, this, camera));
            it = processors.find(camera.sn);
        }
        it->second->enablePreview();
    }
}

// 关闭实时预览（不影响采集与磁盘保存）
void RealSenseCamera::disableSpecialPath()
{
    LOG_INFO("Disable preview (WebSocket) for all cameras");
    for (auto& [sn, processor] : processors) {
        processor->disablePreview();
    }
}

// 停止采集线程和处理器（不负责停止 pipeline）
void RealSenseCamera::stopProcessingThreads()
{
    if (!running) {
        return;
    }
    running = false;
    LOG_INFO("Stopping RealSense processing threads");

    const int THREAD_TIMEOUT_SECONDS = 2;  // 设置2秒超时
    LOG_INFO("等待处理线程结束，超时时间: {} 秒", THREAD_TIMEOUT_SECONDS);

    for (auto& thread : threads) {
        if (thread.joinable()) {
            if (!thread.timed_join(boost::posix_time::seconds(THREAD_TIMEOUT_SECONDS))) {
                LOG_WARN("线程等待超时，尝试中断线程");
                try {
                    thread.interrupt();
                    if (!thread.timed_join(boost::posix_time::milliseconds(500))) {
                        LOG_ERROR("线程无法正常终止。可能存在资源泄露");
                    }
                } catch (const std::exception& e) {
                    LOG_ERROR("线程中断失败: {}", e.what());
                }
            }
        }
    }
    threads.clear();
    LOG_INFO("threads clear success");

    for (auto& [sn, processor] : processors) {
        processor->stop();
    }
    processors.clear();
    LOG_INFO("processors clear success");
}
// 在单独线程中启动摄像头
void RealSenseCamera::startCameraThread(const camera& camera)
{
    LOG_INFO("在单独线程中启动相机: {}", camera.sn);
    try {
        rs2::pipeline pipe;
        rs2::config cfg;
        cfg.enable_device(camera.sn);
        if (color_types.find(camera.color.format) != color_types.end()) {
            try {
                cfg.enable_stream(
                    RS2_STREAM_COLOR,
                    camera.color.width,
                    camera.color.height,
                    color_types.at(camera.color.format),
                    camera.fps
                );
            } catch (const std::exception& e) {
                LOG_ERROR("Color format {} not found in color_types map.", camera.color.format);
            }
        }
        if (camera.depth.format != "none" && camera.depth.format != "")
            cfg.enable_stream(
                RS2_STREAM_DEPTH,
                camera.depth.width,
                camera.depth.height,
                RS2_FORMAT_Z16,
                camera.fps
            );

        // 存储pipeline到成员变量中
        auto pipeline_wrapper = std::make_shared<rs2::pipeline>(pipe);
        if (pipeline_wrapper != nullptr) {
            pipelines[camera.sn] = pipeline_wrapper;
            // 启动pipeline（可能因 USB 带宽竞争导致 set_xu/xioctl 超时）
            pipeline_wrapper->start(cfg);
            ++threads_completed;
            LOG_INFO("启动相机: {}", camera.sn);
        } else {
            LOG_ERROR("启动相机失败: {}", camera.sn);
            ++threads_completed;
        }
    } catch (const rs2::error& e) {
        LOG_ERROR("RealSense 启动相机 {} 失败: {}", camera.sn, e.what());
        ++threads_completed;
    } catch (const std::exception& e) {
        LOG_ERROR("启动相机 {} 失败: {}", camera.sn, e.what());
        ++threads_completed;
    }
}

// 关闭摄像头
void RealSenseCamera::stopCameraThread()
{
    if (!initCamera) {
        LOG_INFO("摄像头未初始化");
        return;
    }
    // 关闭采集线程和处理器
    if (running) {
        stopProcessingThreads();
        LOG_INFO("关闭所有采集任务");
    }

    // 停止所有pipeline
    for (auto& [sn, pipeline] : pipelines) {
        try {
            pipeline->stop();
            LOG_INFO("停止摄像头 pipeline: {}", sn);
        } catch (const std::exception& e) {
            LOG_ERROR("停止摄像头 pipeline 失败: {}, 错误: {}", sn, e.what());
        }
    }
    pipelines.clear();

    // 等待所有摄像头线程结束
    for (auto& thread : camera_threads) {
        if (thread.joinable()) {
            thread.join();
        }
    }
    camera_threads.clear();

    // 重置初始化标志
    initCamera = false;
    threads_completed = 0;
    cameras.clear();

    LOG_INFO("所有摄像头已关闭");
}
void RealSenseCamera::initializeCameras(bool reset)
{
    if (!initCamera) {
        readConfig(CAMERA_PATH);
        if (reset) {
            hardwareResetCamera();
        }
        threads_completed = 0;
        // 顺序启动相机，避免多路 USB 同时配置导致带宽竞争和 Connection timed out
        for (size_t i = 0; i < cameras.size(); ++i) {
            camera_threads.emplace_back(
                boost::thread(&RealSenseCamera::startCameraThread, this, cameras[i])
            );
            // 等待当前相机启动完成，再启动下一个
            while (threads_completed <= static_cast<int>(i)) {
                std::this_thread::sleep_for(std::chrono::milliseconds(10));
            }
            // 相邻相机启动间隔，给 USB 总线留出恢复时间
            if (i + 1 < cameras.size()) {
                std::this_thread::sleep_for(std::chrono::milliseconds(500));
            }
        }
        initCamera = true;
    }
    if (running) {
        LOG_INFO("camera is running");
        return;
    }
    running = true;
}

// reset camera
void RealSenseCamera::resetCamera()
{
    LOG_INFO("开始重置摄像头系统");

    // 1. 停止所有摄像头和相关线程
    stopCameraThread();

    // 2.初始化摄像头
    initializeCameras(true);
}

// hardware reset camera
void RealSenseCamera::hardwareResetCamera()
{
    // 2. 硬件重置配置文件中的特定相机
    try {
        rs2::context ctx;
        rs2::device_list devices = ctx.query_devices();

        // 创建设备SN到设备对象的映射
        std::unordered_map<std::string, rs2::device> device_map;
        for (size_t i = 0; i < devices.size(); ++i) {
            auto dev = devices[i];
            std::string sn = dev.get_info(RS2_CAMERA_INFO_SERIAL_NUMBER);
            device_map[sn] = dev;
        }

        // 只重置cameras向量中配置的相机
        for (const auto& camera : cameras) {
            if (device_map.find(camera.sn) != device_map.end()) {
                auto dev = device_map[camera.sn];
                LOG_INFO("硬件重置配置设备: {} (SN = {})", camera.name, camera.sn);
                try {
                    // 硬件重置设备
                    dev.hardware_reset();
                    LOG_INFO("设备 {} ({}) 硬件重置命令已发送", camera.name, camera.sn);

                    // 等待设备重启
                    std::this_thread::sleep_for(std::chrono::seconds(3));

                } catch (const rs2::error& e) {
                    LOG_ERROR("硬件重置设备 {} ({}) 失败: {}", camera.name, camera.sn, e.what());
                }
            } else {
                LOG_WARN("配置的设备 {} ({}) 未找到或未连接", camera.name, camera.sn);
            }
        }

        // 额外等待时间，确保所有设备完全重启
        LOG_INFO("等待设备完全重启...");
        std::this_thread::sleep_for(std::chrono::seconds(2));

    } catch (const std::exception& e) {
        LOG_ERROR("硬件重置过程中发生错误: {}", e.what());
    }
    LOG_INFO("硬件重置完成");
}