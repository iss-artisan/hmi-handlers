#include "cameraSN.h"

CameraSnUpdater::CameraSnUpdater(
    const std::string& jsonFilePath,
    const std::string& ros2TopicName,
    int ros2TimeoutMs
)
    : jsonFilePath_(jsonFilePath)
    , filePath_("/opt/camera")
    , ros2TopicName_(ros2TopicName)
    , ros2TimeoutMs_(ros2TimeoutMs)
{}

bool CameraSnUpdater::updateCameraSN()
{
    std::unordered_map<std::string, std::string> cameraMap;
    /// 尝试从 ROS2 topic 获取
    if (fetchFromROS2Topic(cameraMap)) {
        // 成功从ROS2获取，更新 /opt/camera 文件
        if (!updateOptCameraFile(cameraMap)) {
            LOG_WARN("更新 /opt/camera 文件失败");
        }
    } else {
        if (!fetchFromFile(cameraMap)) {
            return false;
        }
    }
    // 更新 JSON 文件
    return updateJsonFile(cameraMap);
}

bool CameraSnUpdater::fetchFromROS2Topic(std::unordered_map<std::string, std::string>& cameraMap)
{
    try {
        // 初始化ROS2
        if (!rclcpp::ok()) {
            rclcpp::init(0, nullptr);
        }
        std::cout << "尝试从ROS2话题获取相机SN..." << std::endl;
        auto node = std::make_shared<rclcpp::Node>("camera_sn_updater");
        bool received = false;

        auto callback = [&](const std_msgs::msg::String::SharedPtr msg) {
            // 解析SN
            if (parseCameraSNFromMessage(msg->data, cameraMap)) received = true;
        };

        auto subscription =
            node->create_subscription<std_msgs::msg::String>(ros2TopicName_, 10, callback);
        std::cout << "订阅话题: " << ros2TopicName_ << std::endl;
        // std::this_thread::sleep_for(std::chrono::milliseconds(500));

        // 带超时的spin
        auto start = std::chrono::steady_clock::now();
        while (rclcpp::ok() && !received) {
            rclcpp::spin_some(node);

            // 检查超时
            auto now = std::chrono::steady_clock::now();
            auto elapsed = std::chrono::duration_cast<std::chrono::milliseconds>(now - start);

            if (elapsed.count() >= ros2TimeoutMs_) {
                LOG_WARN("ROS2获取相机SN超时");
                break;
            }

            // 短暂休眠
            std::this_thread::sleep_for(std::chrono::milliseconds(1));
        }

        if (received) {
            return true;
        }

        return false;
    } catch (const std::exception& e) {
        LOG_ERROR("ROS2获取异常: {}", e.what());
        return false;
    }
}

bool CameraSnUpdater::fetchFromFile(std::unordered_map<std::string, std::string>& cameraMap)
{
    LOG_INFO("从文件{}获取相机SN", filePath_);
    // 读取 /opt/camera 文件
    std::ifstream cameraFile(filePath_);
    if (!cameraFile.is_open()) {
        std::cerr << "无法打开 /opt/camera 文件" << std::endl;
        return false;
    }
    std::string line;
    while (std::getline(cameraFile, line)) {
        size_t pos = line.find(':');
        if (pos != std::string::npos) {
            std::string cameraName = line.substr(0, pos);
            std::string sn = line.substr(pos + 1);
            cameraMap[cameraName] = sn;
        }
    }
    cameraFile.close();
    return true;
}

bool CameraSnUpdater::parseCameraSNFromMessage(
    const std::string& message,
    std::unordered_map<std::string, std::string>& cameraMap
)
{
    try {
        std::cout << "收到消息: " << message << std::endl;

        std::stringstream ss(message);
        boost::property_tree::ptree pt;
        boost::property_tree::read_json(ss, pt);

        // 获取 cameraInfo 数组
        auto cameraInfoOpt = pt.get_child_optional("cameraInfo");
        if (!cameraInfoOpt) {
            return false;
        }

        bool found = false;
        for (const auto& cameraPair : *cameraInfoOpt) {
            const auto& camera = cameraPair.second;

            auto posNameOpt = camera.get_optional<std::string>("posName");
            auto snOpt = camera.get_optional<std::string>("sn");

            if (posNameOpt && snOpt) {
                std::string posName = convertPositionName(*posNameOpt);
                std::string sn = *snOpt;

                if (!posName.empty() && !sn.empty()) {
                    cameraMap[posName] = sn;
                    found = true;
                }
            }
        }

        return found;
    } catch (const std::exception& e) {
        LOG_ERROR("解析消息异常: {}", e.what());
        return false;
    }
}

bool CameraSnUpdater::updateJsonFile(const std::unordered_map<std::string, std::string>& cameraMap)
{
    // 读取 camera.json 文件
    boost::property_tree::ptree pt;
    try {
        boost::property_tree::read_json(jsonFilePath_, pt);
        // 更新每个相机的 SN
        for (auto& entry : pt) {
            const std::string& cameraName = entry.first;

            auto it = cameraMap.find(cameraName);
            if (it != cameraMap.end()) {
                const std::string& oldSN = entry.second.get<std::string>("SN", "");
                const std::string& newSN = it->second;

                if (oldSN != newSN) {
                    entry.second.put("SN", newSN);
                    LOG_INFO("更新 [{}]: {} -> {}", cameraName, oldSN, newSN);
                } else {
                    LOG_INFO("[{}] SN 未变化: {}", cameraName, newSN);
                }
            } else {
                LOG_WARN("camera.json 中的相机 [{}] 在数据源中未找到", cameraName);
            }
        }
        // 写回文件
        boost::property_tree::write_json(jsonFilePath_, pt);
        LOG_INFO("成功更新相机 SN");
        return true;
    } catch (const std::exception& e) {
        LOG_ERROR("读取 camera.json 文件失败: {}", e.what());
        return false;
    }
}

std::string CameraSnUpdater::convertPositionName(const std::string& positionName)
{
    // 静态映射表，只初始化一次
    static const std::unordered_map<std::string, std::string> positionMap = {
        {"H_1", "head"},
        {"L_1", "hand_left"},
        {"R_1", "hand_right"}};

    auto it = positionMap.find(positionName);
    if (it != positionMap.end()) {
        return it->second;
    }

    // 未找到返回原值
    LOG_WARN("未知的位置名称: {}", positionName);
    return positionName;
}
bool CameraSnUpdater::updateOptCameraFile(
    const std::unordered_map<std::string, std::string>& cameraMap
)
{
    try {
        /// 读取文件
        std::vector<std::string> lines;
        std::unordered_set<std::string> existingKeys;  // 记录原文件中已存在的 key

        std::ifstream inFile(filePath_);
        if (!inFile.is_open()) {
            LOG_ERROR("无法打开 /opt/camera 文件");
            return false;
        }
        std::string line;
        while (std::getline(inFile, line)) {
            lines.push_back(line);

            // 记录已存在的 key
            size_t pos = line.find(':');
            if (pos != std::string::npos) {
                std::string key = line.substr(0, pos);
                key.erase(0, key.find_first_not_of(" \t"));  // 去除前导空格
                key.erase(key.find_last_not_of(" \t") + 1);  // 去除尾部空格
                if (!key.empty()) {
                    existingKeys.insert(key);
                }
            }
        }
        inFile.close();

        /// 更新文件
        std::ofstream outFile(filePath_);
        if (!outFile.is_open()) {
            LOG_ERROR("无法打开 {} 文件进行写入", filePath_);
            return false;
        }

        // 1. 先写入原文件内容(更新已存在的 key)
        for (const auto& line : lines) {
            size_t pos = line.find(':');
            if (pos != std::string::npos) {
                std::string key = line.substr(0, pos);
                key.erase(0, key.find_first_not_of(" \t"));  // 去除前导空格
                key.erase(key.find_last_not_of(" \t") + 1);  // 去除尾部空格

                auto it = cameraMap.find(key);
                if (it != cameraMap.end()) {
                    outFile << key << ":" << it->second << std::endl;
                    LOG_INFO("  更新 {}文件 [{}]: {}", filePath_, key, it->second);
                } else {
                    // 不在 cameraMap 中,原样写入
                    outFile << line << std::endl;
                }
            } else {
                // 非 key:value 行,原样写入
                outFile << line << std::endl;
            }
        }

        // 2. 追加原文件中不存在的新键值对
        bool hasNewEntries = false;
        for (const auto& [key, value] : cameraMap) {
            if (existingKeys.find(key) == existingKeys.end()) {
                if (!hasNewEntries) {
                    // 在追加新内容前先换行,保持文件整洁
                    outFile << std::endl;
                    hasNewEntries = true;
                }
                outFile << key << ":" << value << std::endl;
                LOG_INFO("  新增 {}文件 [{}]: {}", filePath_, key, value);
            }
        }

        outFile.close();
        LOG_INFO("成功更新 {} 文件", filePath_);
        return true;
    } catch (const std::exception& e) {
        LOG_ERROR("更新 /opt/camera 文件异常: {}", e.what());
        return false;
    }
}

int main()
{
    CameraSnUpdater snUpdater(
        "/data/hmi/hmi-acquire-camera/camera.json",  // camera.json 路径
        "/machine_data_topic",                       // ROS2 topic 名称
        5000                                         // ROS2 超时 5秒
    );

    // 更新相机SN
    if (!snUpdater.updateCameraSN()) {
        LOG_ERROR("无法更新相机SN，程序启动失败");
        return 1;
    }
    return 0;
}