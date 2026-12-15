"""Ingest: download -> parse to JSONL -> embed every chunk -> store in Postgres.

Run: uv run python -m app.ingest
Safe to re-run: all rows are replaced in one transaction.
"""

import json
import sys
import time

import numpy as np

from app import parse
from app.db import connect, init_db
from app.download import download
from app.ollama import DOCUMENT_PREFIX, embed

BATCH = 32


def load_records() -> list[dict]:
    # The JSONL file is the contract between parsing and embedding: what you checked is what gets embedded.
    with open(parse.OUTPUT_PATH, encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def main() -> int:
    download()
    if parse.main() != 0:
        return 1
    records = load_records()

    # Embed everything first, then write. If Ollama fails halfway, the database is untouched,
    # and the write transaction stays short.
    started = time.time()
    vectors = []
    for i in range(0, len(records), BATCH):
        batch = records[i : i + BATCH]
        vectors.extend(embed([DOCUMENT_PREFIX + r["text"] for r in batch]))
        print(f"  embedded {len(vectors)}/{len(records)}")
    print(f"Embedded {len(records)} chunks in {time.time() - started:.0f}s")

    with connect() as conn:
        init_db(conn)
        # One transaction: DELETE and INSERTs commit together, so a reader never sees a half-empty table.
        with conn.transaction():
            conn.execute("DELETE FROM controls")
            with conn.cursor() as cur:
                cur.executemany(
                    """INSERT INTO controls
                       (id, oscal_id, family, family_title, title, parent, enhancement,
                        withdrawn, replaced_by, content, embedding)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                    [
                        (r["id"], r["oscal_id"], r["family"], r["family_title"], r["title"],
                         r["parent"], r["enhancement"], r["withdrawn"], r["replaced_by"],
                         r["text"], np.array(v))
                        for r, v in zip(records, vectors)
                    ],
                )
        count = conn.execute("SELECT count(*) FROM controls").fetchone()[0]

    print(f"Stored {count} rows (JSONL has {len(records)} lines)")
    return 0 if count == len(records) else 1


if __name__ == "__main__":
    sys.exit(main())
