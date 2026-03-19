#include "frameProcessor.h"

FrameProcessor::FrameProcessor(const std::string& cameraId) : _camera_id(cameraId), _running(false)
{
    // 设置默认队列满回调
    _queue_full_callback = [](size_t queue_size) {
        LOG_WARN("帧队列达到预警大小: {}", queue_size);
    };
    // 如果没有线程池，创建固定8个I/O线程
    if (!_thread_pool) {
        constexpr unsigned io_threads = 12;
        _thread_pool = std::make_shared<boost::asio::thread_pool>(io_threads);
        LOG_INFO("创建I/O线程池，线程数: {}", io_threads);
    }
}

FrameProcessor::~FrameProcessor()
{
    stop();
}

void FrameProcessor::start()
{
    if (!_running) {
        LOG_INFO("启动帧处理线程");
        _running = true;
        _processing_thread = std::thread(&FrameProcessor::processingThread, this);
    }
}

void FrameProcessor::processFrames(rs2::frameset frames, const camera& camera)
{
    auto color_frame = frames.get_color_frame();
    auto depth_frame = frames.get_depth_frame();
    // 获取时间，组合成时间格式为：1744696826.340889
    double timestamp = frames.get_timestamp() / 1000.0;
    std::string timestamp_str = std::to_string(timestamp);
    timestamp_str.erase(timestamp_str.find_last_not_of('0') + 1, std::string::npos);
    if (timestamp_str.back() == '.') {
        timestamp_str.pop_back();
    }

    std::unique_lock<std::mutex> lock(_mutex);
    //   将帧添加到队列
    _frame_queue.emplace(color_frame, depth_frame, timestamp_str, camera);

    // 检查队列大小并触发回调
    size_t current_size = _frame_queue.size();
    if (current_size >= _queue_size_warning_threshold && _queue_full_callback) {
        lock.unlock();  // 先释放锁再回调
        _queue_full_callback(current_size);
        lock.lock();
    }

    _cv.notify_one();
}

void FrameProcessor::processingThread()
{
    while (true) {
        std::unique_lock<std::mutex> lock(_mutex);
        _cv.wait(lock, [this]() { return !_frame_queue.empty() || !_running; });
        //   如果队列为空且不在运行状态，则退出
        if (_frame_queue.empty() && !_running) {
            break;
        }

        // 即使停止运行，也要处理队列中的所有帧
        if (!_frame_queue.empty()) {
            FramePair frames = std::move(_frame_queue.front());
            _frame_queue.pop();
            lock.unlock();
            processFramePair(frames);
        }
    }

    // 记录处理完成信息
    LOG_INFO("所有队列中的帧都已处理完成");
}

void FrameProcessor::processFramePair(const FramePair& frames)
{
    boost::asio::post(*_thread_pool, [this, frames]() {
        saveColorFrame(frames.color_frame, frames.timestamp, frames.cam);
    });

    boost::asio::post(*_thread_pool, [this, frames]() {
        saveDepthFrame(frames.depth_frame, frames.timestamp, frames.cam);
    });
}

// 获取时间戳
std::string FrameProcessor::getCurrentTimeStamp() const
{
    auto now = std::chrono::system_clock::now();
    auto millis =
        std::chrono::duration_cast<std::chrono::milliseconds>(now.time_since_epoch()).count();
    double seconds_since_epoch = millis / 1000.0;
    std::stringstream ss;
    ss << std::fixed << std::setprecision(6) << seconds_since_epoch;
    return ss.str();
}

// 保存彩色图像
void FrameProcessor::saveColorFrame(
    rs2::frame color_frame,
    const std::string& timestamp,
    const camera& cam
)
{
    try {
        auto color_vf = color_frame.as<rs2::video_frame>();
        const int w = color_vf.get_width();
        const int h = color_vf.get_height();

        cv::Mat output_image;
        const std::string& format = cam.color.format;

        // 颜色格式处理
        if (auto it = format_map.find(format); it != format_map.end()) {
            const auto& handler = it->second;
            cv::Mat input_image(h, w, handler.cv_type, (void*)color_frame.get_data());

            if (handler.is_grayscale) {
                output_image = input_image.clone();
            } else {
                if (handler.conversion_code == cv::COLOR_YUV2BGR_YUYV) {
                    cv::cvtColor(input_image, output_image, handler.conversion_code);
                } else if (handler.cv_type == CV_8UC4) {
                    cv::Mat temp;
                    cv::cvtColor(input_image, temp, handler.conversion_code);
                    temp.copyTo(output_image);
                } else {
                    cv::cvtColor(input_image, output_image, handler.conversion_code);
                }
            }
        } else {
            LOG_WARN("未知的颜色格式: {}, 默认使用BGR格式", format);
            output_image = cv::Mat(h, w, CV_8UC3, (void*)color_frame.get_data()).clone();
        }

        // 保存到磁盘：仅在 save_enabled_ 为 true 且保存路径已配置时生效
        if (save_enabled_ && !save_root_path_.empty()) {
            std::string base_dir = save_root_path_ + "/camera/" + cam.name + "/color/";
            saveImageWithLimit(base_dir, timestamp, output_image, false, "color");
        }

        // 实时预览：仅在 preview_enabled_ 为 true 且已设置 WebSocketServer 时生效
        // sendFrame 内部会检查当前是否有客户端连接，没有连接则直接返回
        if (preview_enabled_ && ws_server_) {
            ws_server_->sendFrame(cam.name, "color", timestamp, output_image);
        }
    } catch (const std::exception& e) {
        LOG_ERROR("Failed to save color image: {}", e.what());
    }
}

// 保存深度图像
void FrameProcessor::saveDepthFrame(
    rs2::frame depth_frame,
    const std::string& timestamp,
    const camera& cam
)
{
    try {
        // 获取深度帧的宽度和高度
        auto depth_vf = depth_frame.as<rs2::video_frame>();
        const int depth_w = depth_vf.get_width();
        const int depth_h = depth_vf.get_height();

        // 创建OpenCV矩阵
        cv::Mat depth_image(
            depth_h,
            depth_w,
            CV_16UC1,
            (void*)depth_frame.get_data(),
            cv::Mat::AUTO_STEP
        );

        // 深度图仅在保存开启时写盘
        if (save_enabled_ && !save_root_path_.empty()) {
            std::string dir = save_root_path_ + "/camera/" + cam.name + "/depth/";
            saveImageWithLimit(dir, timestamp, depth_image, false, "depth");
        }
        return;  // 保存成功则返回
    } catch (const std::exception& e) {
        LOG_ERROR("Failed to save depth image: {}", e.what());
    }
}

void FrameProcessor::flush()
{
    // 等待线程池中所有任务完成
    _thread_pool->wait();
    LOG_INFO("所有I/O任务已完成");
    //_thread_pool = nullptr;
}

void FrameProcessor::stop()
{
    if (_running) {
        _running = false;
        flush();  // 确保所有缓冲帧被处理
        _cv.notify_all();
        if (_processing_thread.joinable()) {
            _processing_thread.join();
        }
        _thread_pool = nullptr;
    }
}

void FrameProcessor::saveImageWithLimit(
    const std::string& dir,
    const std::string& timestamp,
    const cv::Mat& image,
    bool isLimit,
    std::string type
)
{
    boost::filesystem::create_directories(dir);
    if (isLimit) {
        limitImagesInDirectory(dir);
    }
    std::string filename = dir + (dir.back() == '/' ? "" : "/") + timestamp + ".jpg";
    if (type == "depth") filename = dir + (dir.back() == '/' ? "" : "/") + timestamp + ".png";
    cv::imwrite(filename, image);
}

// 检测过期照片
void FrameProcessor::limitImagesInDirectory(std::string path, int limit)
{
    // 检测path是否存在，不存在创建，然后返回
    if (!boost::filesystem::exists(path)) {
        boost::filesystem::create_directories(path);
        return;
    }
    // 如果存在，检测目录下文件的数量，若不超过limit，返回
    std::vector<boost::filesystem::path> files;
    for (const auto& entry : boost::filesystem::directory_iterator(path)) {
        if (boost::filesystem::is_regular_file(entry) && entry.path().extension() == ".jpg") {
            files.push_back(entry);
        }
    }
    if (files.size() <= limit) {
        return;
    }
    // 如果超过，需要删除时间较早的10张图片，请根据名称来删除，名称就是时间，名称类似：1744696826.340889.jpg
    std::sort(
        files.begin(),
        files.end(),
        [](const boost::filesystem::path& a, const boost::filesystem::path& b) {
            return a.filename().string() < b.filename().string();
        }
    );
    int filesToRemove = std::min(10, static_cast<int>(files.size() - limit));
    for (int i = 0; i < filesToRemove; ++i) {
        try {
            boost::filesystem::remove(files[i]);
        } catch (const std::exception& e) {
            LOG_ERROR("删除过期图片失败: {}", e.what());
        }
    }
}