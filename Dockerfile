FROM python:3.10-slim

LABEL org.opencontainers.image.title="三和 3And"
LABEL org.opencontainers.image.description="天书·观澜·执戈 — 多智能体协作框架"
LABEL org.opencontainers.image.version="0.1.0"

WORKDIR /app

# 系统依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Python 依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 项目代码
COPY . .

# 输出目录
RUN mkdir -p data/outputs

ENV PYTHONUNBUFFERED=1
ENV DEEPSEEK_API_KEY=""
ENV DEEPSEEK_BASE_URL="https://api.deepseek.com/v1"
ENV DEEPSEEK_MODEL="deepseek-chat"

EXPOSE 7860 7861

CMD ["python3", "web_ui.py"]
