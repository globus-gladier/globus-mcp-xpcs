FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml README.md LICENSE ./
COPY src ./src

RUN pip install --no-cache-dir .

EXPOSE 8000

ENV EXTRA_SERVICES=""

CMD ["sh", "-c", "exec globus-mcp-xpcs --host 0.0.0.0 --port 8000 --services transfer compute xpcs $EXTRA_SERVICES"]