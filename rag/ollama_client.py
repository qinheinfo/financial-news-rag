"""Thin wrapper over the Ollama HTTP API: embeddings and chat."""

import time

import requests

from rag import config


def _post(path, payload, timeout=300):
    response = requests.post(f"{config.OLLAMA_URL}{path}", json=payload, timeout=timeout)
    response.raise_for_status()
    return response.json()


# nomic-embed-text expects task prefixes; other models ignore them harmlessly.
DOC_PREFIX = "search_document: "
QUERY_PREFIX = "search_query: "


def embed(texts, is_query=False):
    prefix = QUERY_PREFIX if is_query else DOC_PREFIX
    payload = {
        "model": config.EMBED_MODEL,
        "input": [prefix + t for t in texts],
        "keep_alive": "30m",
    }
    if config.EMBED_ON_CPU:
        payload["options"] = {"num_gpu": 0}
    return _post("/api/embed", payload)["embeddings"]


def chat(messages, temperature=0.0, num_ctx=4096):
    """Return (answer_text, stats)."""
    started = time.perf_counter()
    data = _post(
        "/api/chat",
        {
            "model": config.LLM_MODEL,
            "messages": messages,
            "stream": False,
            "keep_alive": "30m",
            "options": {"temperature": temperature, "num_ctx": num_ctx},
        },
    )
    wall_ms = (time.perf_counter() - started) * 1000
    stats = {
        "llm_ms": round(wall_ms, 1),
        "prompt_tokens": data.get("prompt_eval_count"),
        "output_tokens": data.get("eval_count"),
        "load_ms": round(data.get("load_duration", 0) / 1e6, 1),
    }
    return data["message"]["content"].strip(), stats
