"""The nist command.

  nist ask "question"    answer from the related controls, with cited IDs (LLM)
  nist show SC-7(5)      full text of one control (no LLM)
  nist search "query"    nearest controls and their distances (no LLM)
"""

import argparse
import sys

from app.config import CHAT_NUM_CTX
from app.db import connect
from app.rag import answer
from app.search import get_control, search


def cmd_ask(args) -> int:
    with connect() as conn:
        a, retrieval = answer(conn, args.question, args.k)

    print(a.text)
    if a.ungrounded:
        print("(The model answered without citing any retrieved control, so its answer was withheld.)")
    print()
    if not a.refused:
        print(f"Related controls: {', '.join(a.cited) or '(none cited)'}")
    if a.not_retrieved:
        print(f"Warning: cited but not retrieved (check these): {', '.join(a.not_retrieved)}")

    print(f"\nSearched for: {retrieval.query}")
    print("Retrieved:")
    for rank, c in enumerate(a.controls, 1):
        mark = "*" if c.id in a.cited else " "
        # Controls named in the question have no distance: they were looked up by ID.
        score = "exact" if c.distance is None else f"{c.distance:.3f}"
        print(f" {rank}. {score:>5} {mark} {c.id:<10} {c.title}")

    stats = a.chat
    rw = retrieval.rewrite
    print(f"\n{stats.prompt_tokens} prompt + {stats.answer_tokens} answer tokens, {stats.seconds:.1f}s"
          f" (rewrite: {rw.prompt_tokens + rw.answer_tokens} tokens, {rw.seconds:.1f}s)")
    if stats.prompt_tokens >= CHAT_NUM_CTX:
        print(f"Warning: the prompt filled the {CHAT_NUM_CTX}-token context; it may have been cut")
    return 0


def cmd_show(args) -> int:
    with connect() as conn:
        control = get_control(conn, args.control_id)
    if control is None:
        print(f"{args.control_id} not found (not a control ID)", file=sys.stderr)
        return 1
    print(control.content)
    return 0


def cmd_search(args) -> int:
    with connect() as conn:
        for rank, c in enumerate(search(conn, args.query, args.k), 1):
            print(f"{rank:2}. {c.distance:.3f}  {c.id:<10} {c.title}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="nist", description="Questions over NIST SP 800-53 Rev 5 controls")
    sub = parser.add_subparsers(required=True)

    ask = sub.add_parser("ask", help="answer a question from related controls (LLM)")
    ask.add_argument("question")
    ask.add_argument("-k", type=int, default=5, help="controls to retrieve (default 5)")
    ask.set_defaults(func=cmd_ask)

    show = sub.add_parser("show", help="full text of one control, e.g. SC-7(5) (no LLM)")
    show.add_argument("control_id")
    show.set_defaults(func=cmd_show)

    find = sub.add_parser("search", help="nearest controls to a query (no LLM)")
    find.add_argument("query")
    find.add_argument("-k", type=int, default=5, help="number of results (default 5)")
    find.set_defaults(func=cmd_search)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
