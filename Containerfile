FROM python:3.11-slim

ARG UV_VERSION=0.9.18

RUN apt-get update && apt-get install -y \
    ffmpeg \
    ca-certificates \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install uv
RUN curl -fL \
    https://github.com/astral-sh/uv/releases/download/${UV_VERSION}/uv-x86_64-unknown-linux-gnu.tar.gz \
    -o /tmp/uv.tar.gz \
    && tar -xzf /tmp/uv.tar.gz -C /tmp \
    && mv /tmp/uv*/uv /usr/local/bin/uv \
    && chmod +x /usr/local/bin/uv \
    && rm -rf /tmp/uv*

WORKDIR /app

COPY pyproject.toml uv.lock* ./
COPY README.md ./
COPY src/ src/

RUN uv sync --frozen --no-dev

EXPOSE 50051
CMD ["/app/.venv/bin/python3", "/app/src/ms_tts/main.py"]
