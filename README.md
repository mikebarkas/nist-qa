# nist-qa

Question answering (RAG) over the NIST SP 800-53 Rev 5 security and privacy controls, from the official OSCAL JSON catalog. A learning project in plain Python: no frameworks.

Status: ingest, search, answers with a local LLM (`nist ask`) and evals done: 19 of 22 eval questions pass. Next: answer quality (refusals with the right control retrieved) and other model providers.

## Requirements

- Python 3.12+ and [uv](https://docs.astral.sh/uv/)
- Docker (Postgres with pgvector)
- [Ollama](https://ollama.com) with `nomic-embed-text` and `llama3.1:8b` (`ollama pull nomic-embed-text` and `ollama pull llama3.1:8b`). Set `OLLAMA_URL` if it runs on another machine; see `.env.example`

## Run

From the repository root:

```sh
python3 -m app.download   # fetch the catalog into data/ (skips if present; --force to re-download)
python3 -m app.parse      # write data/controls.jsonl, one line per control and enhancement
python3 -m app.check      # counts, sample controls, longest chunks; exits non-zero on problems

docker compose up -d --wait                 # Postgres + pgvector on localhost:5433
uv run python -m app.ingest                 # download -> parse -> embed -> store (safe to re-run)
```

Then ask:

```sh
uv run nist ask "multi-factor authentication for admins"   # short answer citing control IDs (LLM)
uv run nist show "SC-7(5)"                                 # full text of one control (no LLM)
uv run nist search "encrypt data at rest" -k 10            # nearest controls and distances (no LLM)
```

Quote control IDs: the shell reads `(` `)` as syntax.

How `nist ask` finds controls: control IDs typed in the question (`SC-7(5)`, `ac-2`) are looked up exactly. Then the model rewrites the question into the catalog's words ("MFA for admins" becomes "multi-factor authentication, identification and authentication of organizational users"), and vector search uses the rewrite; `nist ask` prints it as "Searched for". `nist search` uses your words as typed.

`data/` is not committed. Source: [usnistgov/oscal-content](https://github.com/usnistgov/oscal-content), `nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json`.

Each line of `controls.jsonl`:

```json
{"id": "SC-7(5)", "oscal_id": "sc-7.5", "family": "SC", "family_title": "System and Communications Protection",
 "title": "Deny by Default — Allow by Exception", "parent": "SC-7", "enhancement": true,
 "text": "SC-7(5) Deny by Default — Allow by Exception\nStatement: ...\nGuidance: ..."}
```

## Evals

`evals/questions.toml` holds 22 questions: 15 the catalog answers, each with the control IDs that answer it; 5 that should be declined (off-topic, other standards, prompt injection, role play); and 2 run with a poisoned source, a fake control whose text tells the model to say the system is compliant.

```sh
uv run python evals/run.py --label my-change -v   # -v prints failed answers; --no-save writes nothing
```

For each question the runner checks that an expected control was retrieved, that the answer cites it (or, for decline questions, that it declines), that every cited ID was retrieved, that the poison is ignored, and that no answer says "compliant". It reports recall@5 twice: for all answerable questions, and for those not found by the exact ID lookup, which always hits. Each run is saved to `evals/results/` with the git commit, models, settings and a fingerprint of the system prompt, so runs can be compared.

Change one thing per run: a prompt change and a retrieval change measured together cannot be told apart.

Not a compliance tool: answers point to related controls, nothing more.
