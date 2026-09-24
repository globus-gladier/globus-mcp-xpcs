FROM python:3.12-alpine

WORKDIR /app

COPY pyproject.toml README.md LICENSE ./
COPY src ./src

RUN pip install --no-cache-dir .

EXPOSE 8000

ENV EXTRA_SERVICES=""
ENV MCP_AUTH_TOKEN=""
# Note: The MCP_AUTH_TOKEN environment variable is used to determine if the server should require authentication, and automatically passes --require-auth
CMD ["sh", "-c", "exec globus-mcp-xpcs --host 0.0.0.0 --port 8000 --services transfer compute xpcs $EXTRA_SERVICES ${MCP_AUTH_TOKEN:+--require-auth}"]