FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY rsi_harness ./rsi_harness

RUN pip install --no-cache-dir --no-build-isolation .

WORKDIR /workspace
ENTRYPOINT ["rsi-harness"]
