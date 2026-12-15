FROM python:3.12-slim-trixie
RUN sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources \
 && apt-get update && apt-get install -y --no-install-recommends chromium ffmpeg fonts-noto-cjk nodejs \
 && rm -rf /var/lib/apt/lists/*
ENV UV_PYTHON_INSTALL_DIR=/build/python UV_HTTP_TIMEOUT=120
COPY requirements-web.txt /build/
RUN pip install --no-cache-dir uv==0.13.15 \
 && uv venv --python 3.13 /build/pyenv \
 && uv pip install --no-cache --python /build/pyenv/bin/python -r /build/requirements-web.txt
