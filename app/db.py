"""Postgres with pgvector: one table, one row per control or enhancement."""

import psycopg
from pgvector.psycopg import register_vector

from app.config import DATABASE_URL, EMBED_DIM

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS controls (
    id            text PRIMARY KEY,   -- published label: "AC-2", "SC-7(5)"
    oscal_id      text NOT NULL,      -- "ac-2", "sc-7.5"
    family        text NOT NULL,      -- "SC"
    family_title  text NOT NULL,
    title         text NOT NULL,
    parent        text,               -- "SC-7" for an enhancement, NULL for a base control
    enhancement   boolean NOT NULL,
    content       text NOT NULL,      -- the text that was embedded (without the task prefix)
    embedding     vector({EMBED_DIM}) NOT NULL
);

-- Added with withdrawn controls (#7). CREATE TABLE IF NOT EXISTS does not change a
-- table that already exists, so new columns are added here, safe to re-run.
ALTER TABLE controls ADD COLUMN IF NOT EXISTS withdrawn boolean NOT NULL DEFAULT false;
ALTER TABLE controls ADD COLUMN IF NOT EXISTS replaced_by text[] NOT NULL DEFAULT '{{}}';  -- ["AC-2", "AU-6"]

-- Approximate nearest-neighbour index for cosine distance, the metric nomic-embed-text uses.
CREATE INDEX IF NOT EXISTS controls_embedding_idx
    ON controls USING hnsw (embedding vector_cosine_ops);
"""


def connect() -> psycopg.Connection:
    conn = psycopg.connect(DATABASE_URL)
    # The extension must exist before register_vector can look up the vector type.
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    register_vector(conn)  # lets psycopg send and receive vector columns as numpy arrays
    return conn


def init_db(conn: psycopg.Connection) -> None:
    conn.execute(SCHEMA)
    conn.commit()
