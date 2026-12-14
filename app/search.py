"""Nearest-neighbour search over the stored controls. No LLM: just retrieval.

Run: uv run python -m app.search "multi-factor authentication for admins" [-k 10]
"""

import argparse
import sys

import numpy as np

from app.db import connect
from app.ollama import QUERY_PREFIX, embed


def search(conn, question: str, k: int = 5) -> list[tuple[str, str, float]]:
    vector = np.array(embed([QUERY_PREFIX + question])[0])
    # <=> is pgvector's cosine distance: 0 = same direction, 2 = opposite. Lower is closer.
    return conn.execute(
        """SELECT id, title, embedding <=> %s AS distance
           FROM controls ORDER BY distance LIMIT %s""",
        (vector, k),
    ).fetchall()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("question")
    parser.add_argument("-k", type=int, default=5, help="number of results (default 5)")
    args = parser.parse_args()

    with connect() as conn:
        for rank, (id_, title, distance) in enumerate(search(conn, args.question, args.k), 1):
            print(f"{rank:2}. {distance:.3f}  {id_:<10} {title}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
