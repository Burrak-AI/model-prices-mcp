"""AI Model Prices MCP server.

Live per-token prices for 400+ AI models (Claude, GPT, Gemini, Llama, DeepSeek,
Qwen, Mistral, Grok and more), with cost estimates for a prompt or a token
count. Prices come from OpenRouter's public models API (no key needed) and are
cached for an hour.

By Burrak AI (https://burrakai.com). Browser version: https://burrakai.com/tools/token-counter
"""
from __future__ import annotations

import time
from typing import Any

import httpx
from mcp.server.fastmcp import FastMCP

MODELS_URL = "https://openrouter.ai/api/v1/models"
CACHE_SECONDS = 3600
MILLION = 1_000_000
HEADERS = {
    "User-Agent": "model-prices-mcp (+https://github.com/Burrak-AI/model-prices-mcp)",
    "HTTP-Referer": "https://burrakai.com",
    "X-Title": "Burrak AI model-prices-mcp",
}

mcp = FastMCP(
    "model-prices",
    instructions=(
        "Look up current AI model API prices and estimate costs. Prices are USD per 1 million "
        "tokens from OpenRouter's public catalogue. Token counts from text are estimates "
        "(about 4 characters per token); provider tokenizers differ by roughly 10-20%."
    ),
)

_cache: dict[str, Any] = {"at": 0.0, "models": []}


def _price(value: Any) -> float | None:
    try:
        p = float(value)
    except (TypeError, ValueError):
        return None
    return None if p < 0 else p * MILLION


def _load() -> list[dict]:
    if _cache["models"] and time.time() - _cache["at"] < CACHE_SECONDS:
        return _cache["models"]
    resp = httpx.get(MODELS_URL, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    models = []
    for m in resp.json().get("data", []):
        pricing = m.get("pricing") or {}
        inp, out = _price(pricing.get("prompt")), _price(pricing.get("completion"))
        if inp is None or out is None:
            continue  # routers with variable pricing (e.g. auto)
        arch = m.get("architecture") or {}
        models.append({
            "id": m["id"],
            "name": m.get("name", m["id"]),
            "provider": m["id"].split("/", 1)[0],
            "input_per_million": round(inp, 4),
            "output_per_million": round(out, 4),
            "cache_read_per_million": (round(c, 4) if (c := _price(pricing.get("input_cache_read"))) is not None else None),
            "context_length": m.get("context_length"),
            "input_modalities": arch.get("input_modalities", []),
            "output_modalities": arch.get("output_modalities", []),
            "free": inp == 0 and out == 0,
        })
    _cache.update(at=time.time(), models=models)
    return models


def _find(model: str) -> dict | None:
    q = model.strip().lower()
    models = _load()
    for m in models:
        if m["id"].lower() == q:
            return m
    hits = [m for m in models if q in m["id"].lower() or q in m["name"].lower()]
    return min(hits, key=lambda m: len(m["id"])) if hits else None


def _estimate_tokens(text: str) -> int:
    return max(1, round(len(text) / 4)) if text else 0


@mcp.tool()
def list_models(search: str = "", provider: str = "", include_free: bool = True,
                sort_by: str = "input", limit: int = 30) -> dict:
    """List AI models with their API prices (USD per 1M tokens).

    search: substring of the model id or name, e.g. "claude", "gpt-5", "llama".
    provider: provider prefix, e.g. "anthropic", "openai", "google", "deepseek".
    sort_by: "input", "output" or "context" (largest first). limit: max rows (1-200).
    """
    s, p = search.strip().lower(), provider.strip().lower()
    rows = [m for m in _load()
            if (not s or s in m["id"].lower() or s in m["name"].lower())
            and (not p or m["provider"].lower() == p)
            and (include_free or not m["free"])]
    if sort_by == "context":
        rows.sort(key=lambda m: -(m["context_length"] or 0))
    else:
        key = "output_per_million" if sort_by == "output" else "input_per_million"
        rows.sort(key=lambda m: (m[key], m["id"]))
    limit = max(1, min(limit, 200))
    return {"total_matches": len(rows), "models": rows[:limit],
            "unit": "USD per 1M tokens", "source": MODELS_URL}


@mcp.tool()
def get_model_price(model: str) -> dict:
    """Get the price and context window of one model by id or name (e.g. "anthropic/claude-sonnet-4.5" or "sonnet")."""
    m = _find(model)
    if not m:
        return {"error": f"no model matches {model!r}. Try list_models(search=...)."}
    return {**m, "unit": "USD per 1M tokens"}


@mcp.tool()
def estimate_cost(models: list[str], text: str = "", input_tokens: int = 0,
                  output_tokens: int = 500, calls_per_day: int = 1) -> dict:
    """Estimate the API cost of a prompt across one or more models, cheapest first.

    Give either text (tokens are estimated at ~4 characters each) or input_tokens.
    output_tokens: expected reply length per call. calls_per_day: for daily and 30-day monthly totals.
    """
    tokens_in = input_tokens or _estimate_tokens(text)
    results, missing = [], []
    for name in models:
        m = _find(name)
        if not m:
            missing.append(name)
            continue
        per_call = (tokens_in * m["input_per_million"] + output_tokens * m["output_per_million"]) / MILLION
        results.append({"model": m["id"], "per_call_usd": round(per_call, 6),
                        "per_day_usd": round(per_call * calls_per_day, 4),
                        "per_month_usd": round(per_call * calls_per_day * 30, 2),
                        "fits_context": m["context_length"] is None or tokens_in + output_tokens <= m["context_length"]})
    results.sort(key=lambda r: r["per_call_usd"])
    out = {"input_tokens": tokens_in, "input_tokens_estimated": not input_tokens,
           "output_tokens": output_tokens, "calls_per_day": calls_per_day, "results": results}
    if missing:
        out["not_found"] = missing
    return out


@mcp.tool()
def cheapest_models(min_context: int = 0, input_modality: str = "text", output_tokens_ratio: float = 0.25,
                    include_free: bool = False, limit: int = 10) -> dict:
    """Find the cheapest models that meet a minimum context window.

    Ranks by a blended price assuming output_tokens_ratio output tokens per input token
    (0.25 = a typical chat; raise it for long generations). input_modality: "text", "image", "audio" or "file".
    """
    r = max(0.0, output_tokens_ratio)
    rows = [m for m in _load()
            if (m["context_length"] or 0) >= min_context
            and input_modality in m["input_modalities"]
            and (include_free or not m["free"])]
    rows.sort(key=lambda m: m["input_per_million"] + r * m["output_per_million"])
    limit = max(1, min(limit, 50))
    return {"models": [{**m, "blended_per_million": round(m["input_per_million"] + r * m["output_per_million"], 4)}
                       for m in rows[:limit]],
            "assumption": f"{r} output tokens per input token", "unit": "USD per 1M tokens"}


@mcp.tool()
def count_tokens(text: str) -> dict:
    """Estimate how many tokens a text uses (about 4 characters per token for English).

    Exact counts depend on each provider's tokenizer and usually differ by 10-20%.
    """
    return {"characters": len(text), "words": len(text.split()),
            "estimated_tokens": _estimate_tokens(text), "method": "characters / 4"}


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
