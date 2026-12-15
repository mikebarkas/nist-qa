"""Settings read from environment variables, with defaults for local development."""

import os

# Ollama may run on another machine (a homelab server), so its URL is configurable.
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
EMBED_MODEL = os.environ.get("EMBED_MODEL", "nomic-embed-text")

# Context window for embedding, in tokens. Set explicitly: a default that is too small
# cuts long chunks silently. nomic-embed-text was trained on 2048 tokens; our longest
# chunk (PL-2) is about 1,400.
EMBED_NUM_CTX = int(os.environ.get("EMBED_NUM_CTX", "2048"))

CHAT_MODEL = os.environ.get("CHAT_MODEL", "llama3.1:8b")
# Context window for chat, in tokens: system prompt + up to 5 controls of ~1,400 tokens
# + the answer. Ollama's default is smaller and cuts the prompt silently.
CHAT_NUM_CTX = int(os.environ.get("CHAT_NUM_CTX", "8192"))

DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://nist:nist@localhost:5433/nist")

# nomic-embed-text returns 768-dimension vectors.
EMBED_DIM = 768
