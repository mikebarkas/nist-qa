"""Retrieval, no LLM: nearest controls to a question, and exact lookup by control ID."""

import re
from dataclasses import dataclass

import numpy as np
import psycopg

from app.ollama import QUERY_PREFIX, embed


@dataclass
class Control:
    id: str
    title: str
    content: str
    distance: float | None = None  # cosine distance to the question; None for a lookup by ID


def search(conn: psycopg.Connection, question: str, k: int = 5) -> list[Control]:
    vector = np.array(embed([QUERY_PREFIX + question])[0])
    # <=> is pgvector's cosine distance: 0 = same direction, 2 = opposite. Lower is closer.
    rows = conn.execute(
        """SELECT id, title, content, embedding <=> %s AS distance
           FROM controls ORDER BY distance LIMIT %s""",
        (vector, k),
    ).fetchall()
    return [Control(id_, title, content, float(d)) for id_, title, content, d in rows]


def get_control(conn: psycopg.Connection, control_id: str) -> Control | None:
    # IDs are stored as published ("SC-7(5)"); accept "sc-7(5)" too.
    row = conn.execute(
        "SELECT id, title, content FROM controls WHERE id = %s",
        (control_id.strip().upper(),),
    ).fetchone()
    return Control(*row) if row else None


# A control ID typed in a question: "SC-7(5)", "sc-7(5)", "AC-2". Case-insensitive,
# because people type IDs in lower case too.
QUESTION_ID_RE = re.compile(r"\b[a-z]{2}-\d+(?:\(\d+\))?", re.IGNORECASE)


def controls_named_in(conn: psycopg.Connection, text: str) -> list[Control]:
    """Controls whose IDs appear in the text, looked up exactly.

    Vector search cannot find "SC-7(5)": to an embedding model it is a few characters
    with no meaning. A direct lookup can. IDs that are not in the table (withdrawn,
    or a false match such as "ID-19") are skipped.
    """
    found = []
    for control_id in dict.fromkeys(m.upper() for m in QUESTION_ID_RE.findall(text)):
        control = get_control(conn, control_id)
        if control:
            found.append(control)
    return found
