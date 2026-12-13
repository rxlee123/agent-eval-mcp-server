FROM python:3.12-slim
LABEL org.opencontainers.image.source="https://github.com/rxlee123/agent-eval-mcp-server" \
      io.modelcontextprotocol.server.name="io.github.rxlee123/agent-eval-mcp-server"
WORKDIR /app
COPY server.py .
RUN adduser --disabled-password --gecos "" mcp && chown -R mcp:mcp /app
USER mcp
ENTRYPOINT ["python", "server.py"]
