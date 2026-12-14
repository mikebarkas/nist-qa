# nist-qa

Question answering (RAG) over the NIST SP 800-53 Rev 5 security and privacy controls, from the official OSCAL JSON catalog. A learning project in plain Python: no frameworks.

Status: step 1 (ingest) done: download, parse to JSONL, check, embed, store, search. Next: answers with an LLM.

## Requirements

- Python 3.12+ and [uv](https://docs.astral.sh/uv/)
- Docker (Postgres with pgvector)
- [Ollama](https://ollama.com) with `nomic-embed-text` (`ollama pull nomic-embed-text`). Set `OLLAMA_URL` if it runs on another machine; see `.env.example`

## Run

From the repository root:

```sh
python3 -m app.download   # fetch the catalog into data/ (skips if present; --force to re-download)
python3 -m app.parse      # write data/controls.jsonl, one line per control and enhancement
python3 -m app.check      # counts, sample controls, longest chunks; exits non-zero on problems

docker compose up -d --wait                 # Postgres + pgvector on localhost:5433
uv run python -m app.ingest                 # download -> parse -> embed -> store (safe to re-run)
uv run python -m app.search "multi-factor authentication for admins"   # nearest controls, no LLM
```

`data/` is not committed. Source: [usnistgov/oscal-content](https://github.com/usnistgov/oscal-content), `nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json`.

Each line of `controls.jsonl`:

```json
{"id": "SC-7(5)", "oscal_id": "sc-7.5", "family": "SC", "family_title": "System and Communications Protection",
 "title": "Deny by Default — Allow by Exception", "parent": "SC-7", "enhancement": true,
 "text": "SC-7(5) Deny by Default — Allow by Exception\nStatement: ...\nGuidance: ..."}
```

Not a compliance tool: answers point to related controls, nothing more.
