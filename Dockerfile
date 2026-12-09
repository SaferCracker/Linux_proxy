FROM alpine:3.19

LABEL maintainer="proxy_find"
LABEL description="Mihomo Proxy Service with Web UI"

# 安装依赖
RUN apk add --no-cache \
    curl \
    ca-certificates \
    python3 \
    py3-pip \
    tzdata \
    && ln -sf /usr/bin/python3 /usr/bin/python

# 创建目录
WORKDIR /app
RUN mkdir -p /app/config /app/bin /app/scripts

# 复制文件
COPY bin/mihomo /app/bin/mihomo
COPY config/ui /app/config/ui
COPY config/Country.mmdb /app/config/Country.mmdb
COPY scripts/convert-subscription.py /app/scripts/
COPY scripts/ui-proxy.py /app/scripts/
COPY scripts/sub-ui.js /app/scripts/
COPY docker-entrypoint.sh /app/

# 设置权限
RUN chmod +x /app/bin/mihomo /app/docker-entrypoint.sh /app/scripts/ui-proxy.py

# 环境变量
ENV SUBSCRIPTION_URL=""
ENV SECRET="proxy123"
ENV TZ="Asia/Shanghai"

# 暴露端口
# 7890: HTTP/SOCKS 混合端口
# 9090: 管理面板
EXPOSE 7890 9090

# 健康检查
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://127.0.0.1:9090 || exit 1

# 入口
ENTRYPOINT ["/app/docker-entrypoint.sh"]
