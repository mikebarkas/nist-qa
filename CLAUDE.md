# nist-qa

Retrieval-augmented generation (RAG) over the NIST SP 800-53 Rev 5 security and privacy controls catalog, from its OSCAL JSON. A plain Python CLI that answers questions with a short summary and cited control IDs, and refuses when the catalog doesn't cover the question. Keep changes small, clean and explainable.

## Roadmap

1. **Ingest:** one chunk per control and per enhancement, with ID, family and title as metadata. Parse to JSONL first, then embed and store (done)
2. **Search:** embeddings in pgvector; exact lookup for IDs typed in a question; the question rewritten into the catalog's words before vector search (done). Keyword search (hybrid) later, for rare exact terms
3. **Answer:** Ollama, grounded only in retrieved controls, cite control IDs, refuse when not found
4. **Evals:** 20 questions with expected control IDs, recall@5, decline questions included
5. **Providers and cost:** Anthropic and OpenAI next to Ollama; log tokens, latency and cost per question
6. **MCP server:** `search_controls`, `get_control`; used from Claude Code
7. **Later:** an agent that reads a k3s manifest or Terraform plan and points to related controls

## Decisions

- **Answers:** a short summary with control IDs. Full control text only through a direct ID lookup (`nist show SC-7(5)`), which skips the LLM
- **Scope:** SP 800-53 Rev 5 controls only. Baselines (low, moderate, high) maybe later

## Data

- Source: GitHub `usnistgov/oscal-content`, `nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json`
- A script downloads it into `data/`. Downloaded data is not committed
- Structure: `catalog.groups[]` are families (prop `label` = `AC`, `title`). `controls[]` hold `props`, `params`, `parts` and nested `controls[]` for enhancements (`ac-2.1`; only one level deep)
  - Labels: three `label` props per control; the published one (`AC-2`, `AC-2(1)`) is the one without a `class` (others are `zero-padded` and `sp800-53a`)
  - Withdrawn: prop `status` = `withdrawn` (182 of 1196), with links `incorporated-into` or `moved-to`; a few still have a stub statement
  - Parts: `statement` (prose and/or nested `item` parts, label in the item's props: `a.`, `1.`, `(a)`), `guidance` (prose with Markdown links `[AU-02](#au-2)`), plus `assessment-objective` and `assessment-method` parts we ignore
  - Params: either `label` (e.g. `frequency`) or `select` (`choice[]`, optional `how-many: one-or-more`); choices can contain placeholders; some enhancements use a param defined on another control
- Enhancements get their own chunks. Withdrawn controls get a small record ("Withdrawn: incorporated into AC-2, AU-6.") with `replaced_by` IDs; vector search skips them, and an exact ID lookup brings in the controls they point to. Parameter placeholders such as `{{ insert: param, ac-02_odp.01 }}` are replaced with the parameter's label, for example `[organization-defined frequency]`, or `[Selection (one or more): a; b]`

## Stack and constraints

- Python, Postgres with pgvector, Docker Compose
- Ollama for embeddings (`nomic-embed-text`, with the `search_document:` / `search_query:` prefixes) and chat (`llama3.1:8b`). Keep the Ollama URL configurable: Ollama may run on another machine
- Set the context size (`num_ctx`) explicitly: Ollama's default can cut long text silently
- Concepts before frameworks: plain Python, no LangChain
- Costs close to nothing: local models, no paid services unless asked
- Answers always cite control IDs. Wording says "related controls" and "suggestions", never "compliant": this is not a compliance assessment
- Never commit secrets or `.env` files

## Run

- Commands are in the README: `docker compose up -d --wait`, then `uv run python -m app.ingest` (download → parse → embed → store, safe to re-run) and `uv run nist ask | show | search`
- Postgres listens on host port 5433, not 5432, so it does not clash with another local database
- `data/controls.jsonl` is the contract between parsing and embedding: check it (`python3 -m app.check`) before embedding again
