# Image chạy `sa run loop` trên máy chủ Linux (F10.01).
# Không chứa dữ liệu, bí mật hay công cụ triển khai: `data/` và `config/` được gắn vào lúc chạy,
# bí mật đến từ `.env` của compose.

# --- Tầng dựng: cài phụ thuộc chạy từ uv.lock -----------------------------------------------
FROM python:3.13-slim AS build

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /app
RUN pip install --no-cache-dir uv

# Phụ thuộc trước, mã sau: sửa mã không làm dựng lại lớp phụ thuộc.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-default-groups --no-install-project

COPY src ./src
RUN uv sync --locked --no-default-groups

# --- Tầng chạy -------------------------------------------------------------------------------
FROM python:3.13-slim

# `git` cần vì mỗi dự báo ghi commit của mã đã sinh ra nó (F2.03); `restic` cho sao lưu.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates git restic \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 app

ENV TZ=Asia/Ho_Chi_Minh \
    PATH="/app/.venv/bin:${PATH}" \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY --from=build --chown=app:app /app/.venv ./.venv
COPY --chown=app:app pyproject.toml uv.lock ./
COPY --chown=app:app src ./src
COPY --chown=app:app config ./config

# `data/` là thư mục gắn từ máy chủ; tạo sẵn để chạy được cả khi chưa gắn gì.
RUN mkdir -p /app/data && chown app:app /app/data /app
USER app

# Image không có `.git` (`.dockerignore` loại ra), nên tạo một commit cho mã trong image.
# `GIT_COMMIT` là commit thật của mã nguồn, ghi vào thông điệp để truy ngược.
ARG GIT_COMMIT=unknown
RUN git init --quiet \
    && git add --all \
    && git -c user.name=image -c user.email=image@localhost commit --quiet -m "image of ${GIT_COMMIT}"

# Vòng lặp ghi `data/artifacts/loop.heartbeat` sau mỗi chu kỳ. Quá 2 giờ không ghi là vòng lặp
# treo; Docker đánh dấu `unhealthy` và `restart: unless-stopped` khởi động lại khi nó thoát.
HEALTHCHECK --interval=5m --timeout=10s --start-period=30m --retries=2 \
    CMD python -c "import os, sys, time; sys.exit(0 if time.time() - os.path.getmtime('data/artifacts/loop.heartbeat') < 7200 else 1)"

CMD ["sa", "run", "loop"]
