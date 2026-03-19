FROM reg.tqartisan.com/base/python:3.10-ffmpeg

WORKDIR /app

RUN pip config set global.index-url https://mirrors.aliyun.com/pypi/simple/ && \
    pip config set install.trusted-host mirrors.aliyun.com

# 第一步：复制 pyproject.toml 和 src/ 目录（仅用于依赖解析）
# 注意：必须同时有 pyproject.toml 和 src/
COPY . /app/

# 设置环境变量，告知程序配置文件的根目录位置
ENV CONFIG_PATH=/app

# 安装依赖（此时 setuptools 能找到 src/）
RUN pip install --no-cache-dir .

# 设置正确的文件权限
RUN chmod -R 755 /app

CMD ["python", "-m", "postprocess.main"]
#CMD ["sleep", "99999"]