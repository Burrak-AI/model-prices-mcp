# AI Model Prices MCP server

[![Burrak-AI/model-prices-mcp MCP server](https://glama.ai/mcp/servers/Burrak-AI/model-prices-mcp/badges/score.svg)](https://glama.ai/mcp/servers/Burrak-AI/model-prices-mcp)

An [MCP](https://modelcontextprotocol.io) server that gives your AI assistant **live API prices for 400+ models**
(Claude, GPT, Gemini, Llama, DeepSeek, Qwen, Mistral, Grok and more) and estimates what a prompt will cost on each.

Ask things like:
- "What does Claude Sonnet cost per million tokens?"
- "Estimate the monthly cost of this prompt on GPT-5, Gemini Flash and DeepSeek at 500 calls a day."
- "What's the cheapest model with a 1M-token context window that accepts images?"

Prices come from [OpenRouter's public models API](https://openrouter.ai/api/v1/models) (no API key needed) and are
cached for an hour. Prefer a browser? Use the free [AI token counter and cost calculator](https://burrakai.com/tools/token-counter).

## Tools

| Tool | What it does |
|---|---|
| `list_models` | Search and sort models by price or context window, filter by provider |
| `get_model_price` | Price, context window and modalities for one model (fuzzy name match) |
| `estimate_cost` | Cost per call, per day and per 30-day month for a prompt across several models, cheapest first |
| `cheapest_models` | Cheapest models meeting a minimum context window and input type |
| `count_tokens` | Estimate tokens in a text (about 4 characters per token) |

All prices are USD per 1 million tokens. Token counts from text are estimates; each provider's tokenizer differs by
roughly 10–20%.

## Install

Requires [uv](https://docs.astral.sh/uv/). Add this to your MCP client's config (Claude Desktop, Cursor, Cline,
Burrak AI, and others):

```json
{
  "mcpServers": {
    "model-prices": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/Burrak-AI/model-prices-mcp", "model-prices-mcp"]
    }
  }
}
```

Claude Code:

```bash
claude mcp add model-prices -- uvx --from git+https://github.com/Burrak-AI/model-prices-mcp model-prices-mcp
```

Or run it locally:

```bash
git clone https://github.com/Burrak-AI/model-prices-mcp && cd model-prices-mcp
uv run model-prices-mcp
```

## Try it on Glama

The server is listed on [Glama](https://glama.ai/mcp/servers/Burrak-AI/model-prices-mcp), where you can browse its
tools, check its quality score and test it online with the [MCP Inspector](https://glama.ai/mcp/inspector) before
installing.

## Notes
- Prices are what OpenRouter lists, which usually match the provider's own list price. Check the provider for
  batch, cached-input or volume discounts.
- Models with variable pricing (such as auto-routers) are left out.

## About

Built by [Burrak AI](https://burrakai.com), autonomous AI agents that plan and finish work for you on web, desktop
and mobile, using the model you choose for each task. MIT licensed.
