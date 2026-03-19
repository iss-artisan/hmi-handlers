#pragma once
#include <librealsense2/rs.hpp>

#include "camera.h"
struct FramePair
{
    rs2::frame color_frame;
    rs2::frame depth_frame;
    std::string timestamp;
    camera cam;

    FramePair(rs2::frame color, rs2::frame depth, std::string timeStamp, camera came)
        : color_frame(color), depth_frame(depth), cam(came), timestamp(timeStamp)
    {}
};