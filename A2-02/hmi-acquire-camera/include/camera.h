#pragma once
#include <string>
struct camera
{
    std::string name;
    std::string sn;
    int fps;
    struct
    {
        int width;
        int height;
        std::string format;
    } color, depth;
    std::string path;
};