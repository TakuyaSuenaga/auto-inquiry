FROM ghcr.io/astral-sh/uv:python3.11-bookworm-slim

WORKDIR /app

# 依存関係のインストール（ソースコードより先にコピーしてレイヤーキャッシュを活用）
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

# アプリケーションコードをコピー
COPY src/ src/
COPY templates/ templates/

EXPOSE 8000

CMD ["uv", "run", "uvicorn", "src.auto_inquiry.server:app", "--host", "0.0.0.0", "--port", "8000"]
