#pragma once
#define BOOST_BIND_GLOBAL_PLACEHOLDERS
#include <atomic>
#include <boost/property_tree/json_parser.hpp>
#include <boost/property_tree/ptree.hpp>
#include <chrono>
#include <fstream>
#include <rclcpp/rclcpp.hpp>
#include <sstream>
#include <std_msgs/msg/string.hpp>
#include <string>
#include <thread>
#include <unordered_map>
#include <unordered_set>
#include <vector>

#include "logger.h"

/**
 * @brief 相机SN更新器
 *
 * 负责使用多个策略尝试获取相机SN，并更新到camera.json文件
 * 如果所有策略都失败，程序将无法继续运行
 */
class CameraSnUpdater
{
public:
    /**
     * @brief 构造函数
     * @param jsonFilePath camera.json 文件路径
     * @param ros2TopicName ROS2 topic 名称
     * @param ros2TimeoutMs ROS2 topic 获取超时时间
     */
    explicit CameraSnUpdater(
        const std::string& jsonFilePath = "/data/hmi/hmi-acquire-camera/camera.json",
        const std::string& ros2TopicName = "/machine_data_topic",
        int ros2TimeoutMs = 5000
    );

    /**
     * @brief 更新相机SN
     *
     * @note 执行顺序：
     *  1. 尝试从ros2 topic 获取
     *  2. 失败则从 /opt/camera 文件读取
     */
    bool updateCameraSN();

private:
    /**
     * @brief 从ROS2 topic 获取相机SN
     */
    bool fetchFromROS2Topic(std::unordered_map<std::string, std::string>& cameraMap);

    /**
     * @brief 解析从ros2 topic的数据
     */
    bool parseCameraSNFromMessage(
        const std::string& message,
        std::unordered_map<std::string, std::string>& cameraMap
    );
    /**
     * @brief 从文件中获取相机SN
     */
    bool fetchFromFile(std::unordered_map<std::string, std::string>& cameraMap);

    /**
     * @brief 更新json文件
     */
    bool updateJsonFile(const std::unordered_map<std::string, std::string>& cameraMap);

    /**
     * @brief 转换位置名称
     */
    std::string convertPositionName(const std::string& positionName);

    /**
     * @brief 更新 /opt/camera 文件
     */
    bool updateOptCameraFile(const std::unordered_map<std::string, std::string>& cameraMap);

    /// 成员变量
    std::string jsonFilePath_;   /// camera.json 文件路径
    std::string filePath_;       /// /opt/camera 文件路径
    std::string ros2TopicName_;  /// ROS2 topic 名称
    int ros2TimeoutMs_;          /// ROS2 获取超时时间
};