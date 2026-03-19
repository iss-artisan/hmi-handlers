# Data Acquisition Camera Project

## 项目概述

本项目是一个基于 Intel RealSense SDK 的数据采集系统，用于从兼容的摄像头设备获取高质量的深度和彩色图像数据。

## 依赖要求

- **librealsense2**: 必须安装 librealsense2 SDK
  - 安装指南: [librealsense2 GitHub](https://github.com/IntelRealSense/librealsense)

## 配置说明

1. 在使用本项目前，请先配置相机参数
2. 配置文件路径: `config/camera.json`
3. 配置内容包括:
   - 分辨率设置
   - 帧率设置
   - 深度流参数
   - 彩色流参数

## 使用说明

1. 确保相机设备已正确连接
2. 根据需求修改配置文件
3. 运行主程序开始数据采集
