"""Ollama over plain HTTP, no client library: embed text and chat."""

from dataclasses import dataclass

import httpx

from app.config import CHAT_MODEL, CHAT_NUM_CTX, EMBED_MODEL, EMBED_NUM_CTX, OLLAMA_URL

# nomic-embed-text was trained with task prefixes. Documents and questions get different
# prefixes so a short question lands near the control that answers it.
DOCUMENT_PREFIX = "search_document: "
QUERY_PREFIX = "search_query: "


def embed(texts: list[str]) -> list[list[float]]:
    response = httpx.post(
        f"{OLLAMA_URL}/api/embed",
        json={
            "model": EMBED_MODEL,
            "input": texts,
            "options": {"num_ctx": EMBED_NUM_CTX},
            # By default Ollama cuts text that does not fit and says nothing.
            # With truncate off, a chunk that is too long fails loudly instead.
            "truncate": False,
        },
        timeout=300,
    )
    response.raise_for_status()
    return response.json()["embeddings"]


@dataclass
class ChatResult:
    text: str
    prompt_tokens: int  # tokens the model read: system prompt + sources + question
    answer_tokens: int  # tokens the model wrote
    seconds: float


def chat(system: str, user: str) -> ChatResult:
    response = httpx.post(
        f"{OLLAMA_URL}/api/chat",
        json={
            "model": CHAT_MODEL,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "stream": False,
            # temperature 0: the same question gives the same answer, which evals need.
            "options": {"temperature": 0, "num_ctx": CHAT_NUM_CTX},
        },
        timeout=300,
    )
    response.raise_for_status()
    data = response.json()
    return ChatResult(
        text=data["message"]["content"],
        prompt_tokens=data.get("prompt_eval_count", 0),
        answer_tokens=data.get("eval_count", 0),
        seconds=data.get("total_duration", 0) / 1e9,  # Ollama reports nanoseconds
    )
