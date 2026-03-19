# Makefile for building binary package (Release/Debug)

.PHONY: build clean help package debug package-debug

# 产物输出目录
DIST_DIR := dist

# 包名与版本号：
# - 若当前正好在某个 tag 上，优先用 tag 名称
# - 否则用当前分支名
# - 若处于 detached HEAD 且没有 tag，则回退到短 commit id
VERSION := $(shell \
	git describe --tags --exact-match 2>/dev/null || { \
		BR=$$(git rev-parse --abbrev-ref HEAD 2>/dev/null); \
		if [ "$$BR" != "HEAD" ] && [ -n "$$BR" ]; then echo "$$BR"; \
		else git rev-parse --short HEAD 2>/dev/null; fi; \
	} \
)
PKG_NAME := hmi-acquire-camera-$(VERSION).tar

# 默认构建（不指定 CMAKE_BUILD_TYPE，由 CMake 自己决定，通常是 Release）
build: clean
	@echo "Building project (default / Release)..."
	mkdir -p build
	cd build && cmake .. && make
	
# Debug 构建：开启 AddressSanitizer 等调试选项
debug: clean
	@echo "Building project in Debug mode (with AddressSanitizer)..."
	mkdir -p build
	cd build && cmake -DCMAKE_BUILD_TYPE=Debug .. && make

# Release 打包：生成 hmi-acquire-camera 目录
package: build
	@echo "Packaging Release build..."
	mkdir -p hmi-acquire-camera
	mv build hmi-acquire-camera
	cp -rf config hmi-acquire-camera
	cp README.md hmi-acquire-camera
	cp CMakeLists.txt hmi-acquire-camera
	cp start.sh hmi-acquire-camera
	cd hmi-acquire-camera && chmod +x start.sh
	mkdir -p "$(DIST_DIR)"
	rm -rf "$(DIST_DIR)/hmi-acquire-camera"
	cp -a hmi-acquire-camera "$(DIST_DIR)/"
	tar -C "$(DIST_DIR)" -cf "$(DIST_DIR)/$(PKG_NAME)" hmi-acquire-camera
	@echo "Created: $(DIST_DIR)/$(PKG_NAME)"
	rm -rf hmi-acquire-camera
	rm -rf "$(DIST_DIR)/hmi-acquire-camera"

# Debug 打包：生成 hmi-acquire-camera-debug 目录，内含 Debug+ASan 版本
package-debug: debug
	@echo "Packaging Debug build (with AddressSanitizer)..."
	mkdir -p hmi-acquire-camera
	mv build hmi-acquire-camera
	cp -rf config hmi-acquire-camera
	cp README.md hmi-acquire-camera
	cp CMakeLists.txt hmi-acquire-camera
	cp start.sh hmi-acquire-camera
	cd hmi-acquire-camera && chmod +x start.sh
	mkdir -p "$(DIST_DIR)"
	rm -rf "$(DIST_DIR)/hmi-acquire-camera"
	cp -a hmi-acquire-camera "$(DIST_DIR)/"
	tar -C "$(DIST_DIR)" -cf "$(DIST_DIR)/$(PKG_NAME)" hmi-acquire-camera
	@echo "Created: $(DIST_DIR)/$(PKG_NAME)"
	rm -rf hmi-acquire-camera
	rm -rf "$(DIST_DIR)/hmi-acquire-camera"
	

# Target to clean generated files
clean:
	@echo "Cleaning up..."
	rm -rf build
	rm -rf hmi-acquire-camera
	rm -rf hmi-acquire-camera-debug
	rm -rf "$(DIST_DIR)"


help:
	@echo "Available targets:"
	@echo "  package        - Package the project (Release)"
	@echo "  package-debug  - Package the project in Debug mode (with ASan)"
	@echo "  build          - Build the project (default / Release)"
	@echo "  debug          - Build the project in Debug mode"
	@echo "  clean          - Clean generated files"
	@echo "  help           - Show this help message"