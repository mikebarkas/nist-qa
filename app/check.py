"""Sanity checks on data/controls.jsonl before we embed anything.

Run: python3 -m app.check
"""

import json
import sys

from app.download import CATALOG_PATH
from app.parse import OUTPUT_PATH, is_withdrawn, load_catalog, walk_controls

SHOW_IDS = ["AC-2", "IA-2(1)", "SC-7(5)", "AC-13"]


def main() -> int:
    if not OUTPUT_PATH.exists():
        print(f"Missing {OUTPUT_PATH}. Run: python3 -m app.parse", file=sys.stderr)
        return 1

    with open(OUTPUT_PATH, encoding="utf-8") as f:
        records = [json.loads(line) for line in f]

    # Every control in the catalog gets a record, withdrawn ones included.
    catalog = load_catalog(CATALOG_PATH)
    in_catalog = [
        control
        for group in catalog["groups"]
        for control, _ in walk_controls(group.get("controls", []))
    ]
    withdrawn_in_catalog = sum(1 for control in in_catalog if is_withdrawn(control))

    active = [r for r in records if not r["withdrawn"]]
    withdrawn = [r for r in records if r["withdrawn"]]
    base = [r for r in active if not r["enhancement"]]
    enhancements = [r for r in active if r["enhancement"]]
    families = {r["family"] for r in records}

    print("== Counts")
    print(f"families:           {len(families)}")
    print(f"base controls:      {len(base)}")
    print(f"enhancements:       {len(enhancements)}")
    print(f"withdrawn records:  {len(withdrawn)}")
    print(f"total chunks:       {len(records)} (catalog has {len(in_catalog)})")

    ok = len(records) == len(in_catalog) and len(withdrawn) == withdrawn_in_catalog

    # A withdrawn record points to controls that must exist and be active, or retrieval
    # would follow it to nothing.
    by_id = {r["id"]: r for r in records}
    bad_targets = [
        (r["id"], t) for r in withdrawn for t in r["replaced_by"]
        if t not in by_id or by_id[t]["withdrawn"]
    ]
    print(f"bad replaced_by:    {len(bad_targets)} {bad_targets[:5]}")
    ok &= not bad_targets

    leftovers = [r["id"] for r in records if "{{" in r["text"]]
    print(f"'{{{{ insert' left:    {len(leftovers)} {leftovers[:5]}")
    ok &= not leftovers

    links = [r["id"] for r in records if "](#" in r["text"]]
    print(f"markdown links left: {len(links)} {links[:5]}")
    ok &= not links

    doubled = [r["id"] for r in records if "organization-defined organization-defined" in r["text"]]
    print(f"doubled org-defined: {len(doubled)} {doubled[:5]}")
    ok &= not doubled

    ids = [r["id"] for r in records]
    duplicates = len(ids) - len(set(ids))
    print(f"duplicate ids:      {duplicates}")
    ok &= duplicates == 0

    for cid in SHOW_IDS:
        print(f"\n== {cid}")
        print(by_id[cid]["text"] if cid in by_id else "NOT FOUND")
        ok &= cid in by_id

    # Embedding models have a context limit counted in tokens. Text past the
    # limit can be cut silently, so we need to know how long the longest chunks are.
    # chars / 4 is a rough rule of thumb for English text.
    print("\n== Longest chunks (chars, ~tokens = chars / 4)")
    for r in sorted(active, key=lambda r: len(r["text"]), reverse=True)[:5]:
        print(f"{r['id']:10} {len(r['text']):6} chars  ~{len(r['text']) // 4:5} tokens")

    # Active controls only: the short withdrawn records would pull the median down.
    lengths = sorted(len(r["text"]) for r in active)
    median = lengths[len(lengths) // 2]
    over_2048 = sum(1 for n in lengths if n / 4 > 2048)
    over_512 = sum(1 for n in lengths if n / 4 > 512)
    print(f"median: {median} chars (~{median // 4} tokens)")
    print(f"chunks over ~512 tokens: {over_512}; over ~2048 tokens: {over_2048}")

    print("\nOK" if ok else "\nPROBLEMS FOUND")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
