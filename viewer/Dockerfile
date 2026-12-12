FROM rclone/rclone:latest AS rc

FROM python:3.12-slim
COPY --from=rc /usr/local/bin/rclone /usr/local/bin/rclone
RUN pip install --no-cache-dir pillow \
 && useradd -r -u 10001 app && mkdir -p /cache && chown app /cache
WORKDIR /app
COPY server.py index.html ./
USER app
ENV RCLONE=/usr/local/bin/rclone CACHE_DIR=/cache VIEWER_HOST=0.0.0.0 VIEWER_PORT=8081 \
    DAV_HOST=127.0.0.1 DAV_PORT=8080
CMD ["python", "-I", "server.py"]
