"""Ollama over plain HTTP, no client library. Only embeddings for now; chat comes in step 3."""

import httpx

from app.config import EMBED_MODEL, EMBED_NUM_CTX, OLLAMA_URL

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
