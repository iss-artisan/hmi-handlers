cmake_minimum_required(VERSION 3.10)
project(DataAcquireCameraProject)
set(CMAKE_CXX_STANDARD 17)  # 降级到C++17
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# AddressSanitizer 设置（调试时启用）
if(CMAKE_BUILD_TYPE STREQUAL "Debug")
    message(STATUS "Enable AddressSanitizer for Debug build")
    set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} -fsanitize=address -fno-omit-frame-pointer -g")
    set(CMAKE_EXE_LINKER_FLAGS "${CMAKE_EXE_LINKER_FLAGS} -fsanitize=address")
endif()

include_directories(include)

find_package(spdlog REQUIRED)
find_package(rclcpp REQUIRED)
find_package(std_msgs REQUIRED)
find_package(OpenCV REQUIRED)
find_package(Boost REQUIRED COMPONENTS thread filesystem system)
find_package(websocketpp)


link_directories(${CMAKE_CURRENT_SOURCE_DIR}/lib/librealsense2)

add_executable(sn-getter
    src/logger.cpp 
    src/settings.cpp
    src/cameraSN.cpp
)

target_link_libraries(sn-getter
    spdlog::spdlog 
    rclcpp::rclcpp
    std_msgs::std_msgs__rosidl_typesupport_cpp
)

add_executable(hmi-acquire-camera
    src/main.cpp 
    src/logger.cpp 
    src/settings.cpp
    src/capabilitiesReporter.cpp
    src/socket.cpp 
    src/http_handlers.cpp
    src/realSenseCamera.cpp 
    src/frameProcessor.cpp
    src/websocketServer.cpp
)
target_link_libraries(hmi-acquire-camera
    spdlog::spdlog 
    ${OpenCV_LIBS}
    ${Boost_LIBRARIES}
    realsense2
    websocketpp::websocketpp
)