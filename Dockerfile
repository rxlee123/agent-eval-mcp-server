FROM python:3.12-slim
LABEL org.opencontainers.image.source="https://github.com/rxlee123/agent-eval-mcp-server" \
      io.modelcontextprotocol.server.name="io.github.rxlee123/agent-eval-mcp-server"
WORKDIR /app
COPY server.py .
ENTRYPOINT ["python", "server.py"]
