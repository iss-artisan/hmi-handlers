#include "main.h"

int main()
{
    // 使用相对路径调用同一构建目录下的 sn-getter，可与 build 目录一起部署
    int result = system("./sn-getter");

    if (result != 0) {
        LOG_ERROR("相机SN更新失败，返回码: {}", result);
        return 1;
    }

    // 启动 HTTP / WebSocket / 相机服务，端口等从配置文件加载
    startServer();
    return 0;
}
