"""Retrieval, no LLM: nearest controls to a question, and exact lookup by control ID."""

import re
from dataclasses import dataclass, field

import numpy as np
import psycopg

from app.ollama import QUERY_PREFIX, embed


@dataclass
class Control:
    id: str
    title: str
    content: str
    distance: float | None = None  # cosine distance to the question; None for a lookup by ID
    replaced_by: list[str] = field(default_factory=list)  # set only on a withdrawn control


def search(conn: psycopg.Connection, question: str, k: int = 5) -> list[Control]:
    vector = np.array(embed([QUERY_PREFIX + question])[0])
    # <=> is pgvector's cosine distance: 0 = same direction, 2 = opposite. Lower is closer.
    # Withdrawn controls are only found by exact ID: their records are short, mostly a
    # title, and have no requirements of their own to suggest.
    rows = conn.execute(
        """SELECT id, title, content, embedding <=> %s AS distance
           FROM controls WHERE NOT withdrawn ORDER BY distance LIMIT %s""",
        (vector, k),
    ).fetchall()
    return [Control(id_, title, content, float(d)) for id_, title, content, d in rows]


def get_control(conn: psycopg.Connection, control_id: str) -> Control | None:
    # IDs are stored as published ("SC-7(5)"); accept "sc-7(5)" too.
    row = conn.execute(
        "SELECT id, title, content, replaced_by FROM controls WHERE id = %s",
        (control_id.strip().upper(),),
    ).fetchone()
    if not row:
        return None
    id_, title, content, replaced_by = row
    return Control(id_, title, content, replaced_by=replaced_by)


# A control ID typed in a question: "SC-7(5)", "sc-7(5)", "AC-2". Case-insensitive,
# because people type IDs in lower case too.
QUESTION_ID_RE = re.compile(r"\b[a-z]{2}-\d+(?:\(\d+\))?", re.IGNORECASE)


def controls_named_in(conn: psycopg.Connection, text: str) -> list[Control]:
    """Controls whose IDs appear in the text, looked up exactly.

    Vector search cannot find "SC-7(5)": to an embedding model it is a few characters
    with no meaning. A direct lookup can. IDs that are not in the table (a false match
    such as "ID-19") are skipped.

    A withdrawn control is followed by the controls it was incorporated into or moved
    to: "AC-13" brings AC-2 and AU-6, which hold its content now.
    """
    found = {}
    for control_id in dict.fromkeys(m.upper() for m in QUESTION_ID_RE.findall(text)):
        control = get_control(conn, control_id)
        if not control:
            continue
        found.setdefault(control.id, control)
        for replacement_id in control.replaced_by:
            if replacement_id not in found:
                replacement = get_control(conn, replacement_id)
                if replacement:
                    found[replacement.id] = replacement
    return list(found.values())
