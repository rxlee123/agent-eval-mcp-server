# Install agent-eval-mcp-server

Offline golden evaluations and regression checks for AI agents. The local stdio server requires no API keys.

## Run with Docker

With Docker running and access to GHCR, start the server with the following command.

```bash
docker run -i --rm ghcr.io/rxlee123/agent-eval-mcp-server:1.0.4
```

For an MCP client, skip the manual start. Merge the entry into your existing settings and restart the client. The client launches Docker and sends JSON-RPC over stdio.

## Claude Desktop, Cursor and Cline

Use `claude_desktop_config.json` for Claude Desktop, `.cursor/mcp.json` for Cursor or `cline_mcp_settings.json` for Cline.

```json
{
  "mcpServers": {
    "agent-eval": {
      "command": "docker",
      "args": [
        "run",
        "-i",
        "--rm",
        "ghcr.io/rxlee123/agent-eval-mcp-server:1.0.4"
      ]
    }
  }
}
```

## VS Code

Save the server in `.vscode/mcp.json` and start it from the MCP server list.

```json
{
  "servers": {
    "agent-eval": {
      "type": "stdio",
      "command": "docker",
      "args": [
        "run",
        "-i",
        "--rm",
        "ghcr.io/rxlee123/agent-eval-mcp-server:1.0.4"
      ]
    }
  }
}
```

## Run from source

From the repository root with Python 3.10+ in a virtual environment, run the following commands.

```bash
python server.py
```

## Verify discovery

The client's tool list should include `score_agent_eval`, `diff_eval_runs`, `audit_eval_coverage`, `check_tool_call_contract`.
