# agent-eval-mcp-server

<img src="assets/logo-400.png" alt="agent-eval-mcp-server logo" width="96" height="96">

**Official MCP Registry:** `io.github.rxlee123/agent-eval-mcp-server`

Run v1.0.5 over stdio:

```sh
docker run --rm -i ghcr.io/rxlee123/agent-eval-mcp-server:1.0.5
```

Zero-dependency, offline MCP stdio server for golden evaluation and regression checks of AI agents (Python 3.10+).

Tools: `score_agent_eval` supports exact, substring, regex, JSON path, tool-call assertions and latency/token limits; `diff_eval_runs` reports fixed/regressed cases and pass-rate, latency and cost drift with a CI gate; `audit_eval_coverage` finds category gaps, duplicate prompts, edge/adversarial cases and missing assertions; `check_tool_call_contract` validates allowed tools, required argument keys/types, forbidden patterns and call bounds.

Run `python3 server.py`. JSON-RPC MCP methods are initialize, tools/list and tools/call. All evaluation data is processed locally.

If an agent picks the wrong tool, review the descriptions it sees in `tools/list` with the [MCP TDQS Scorer](https://rxlee123.github.io/tools/mcp-tdqs-scorer.html) or the [offline Python CLI](https://gist.github.com/rxlee123/2a8983b7045db001c60e654a8358eb1c).

Planning a comparison? The [Agent Eval Power Calculator](https://gist.github.com/rxlee123/4bc55aa1eb02680cf772154713ea29e0) estimates independent sample counts and run costs locally with Python 3.10+.

Prefer a browser? Try the [AI Agent Eval Sample-Size & CI Cost Planner](https://rxlee123.github.io/tools/agent-eval-suite-planner.html).

## Glama listing

[![rxlee123/agent-eval-mcp-server MCP server](https://glama.ai/mcp/servers/rxlee123/agent-eval-mcp-server/badges/score.svg)](https://glama.ai/mcp/servers/rxlee123/agent-eval-mcp-server)

Deploy or inspect the server from its Glama listing, or try it without installing anything in the [MCP Inspector](https://glama.ai/mcp/inspector).

Product resources: [Agent Eval Diff](https://rxlee123.github.io/tools/agent-eval-diff.html) · [agent-eval-core](https://github.com/rxlee123/agent-eval-core) · [$19 AgentEval CI Pro Kit](https://rxlee3.gumroad.com/l/zslfej) · [$39 5-in-1 Suite](https://rxlee3.gumroad.com/l/qklfjg).

The [7-in-1 All-Access Suite ($49)](https://rxlee3.gumroad.com/l/memccg) saves $80 compared with buying all seven kits separately.

MIT licensed.
