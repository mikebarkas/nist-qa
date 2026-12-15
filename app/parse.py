"""Parse the OSCAL catalog into data/controls.jsonl: one line per control and per enhancement.

Run: python3 -m app.parse
"""

import json
import re
import sys
from pathlib import Path

from app.download import CATALOG_PATH, DATA_DIR

OUTPUT_PATH = DATA_DIR / "controls.jsonl"

# {{ insert: param, ac-02_odp.01 }} -> group(1) = "ac-02_odp.01"
INSERT_RE = re.compile(r"\{\{\s*insert:\s*param,\s*([^\s}]+)\s*\}\}")
# Guidance links to other controls or references in Markdown: [AU-02](#au-2).
# Keep the visible text, drop the "#uuid" target: it means nothing to an embedding model.
LINK_RE = re.compile(r"\[([^\]]+)\]\(#[^)]*\)")


def load_catalog(path: Path = CATALOG_PATH) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)["catalog"]


def prop(item: dict, name: str) -> str | None:
    """Return the value of the first prop with this name and NO class.

    Controls carry three "label" props: "AC-2" (no class), "AC-02" (class
    zero-padded) and "AC-02" (class sp800-53a). The one without a class is
    the label as published, so that is the one we want.
    """
    for p in item.get("props", []):
        if p["name"] == name and "class" not in p:
            return p["value"]
    return None


def is_withdrawn(control: dict) -> bool:
    return prop(control, "status") == "withdrawn"


def walk_controls(controls: list, parent: dict | None = None):
    """Yield (control, parent) for every control, then its enhancements (nested controls[])."""
    for control in controls:
        yield control, parent
        yield from walk_controls(control.get("controls", []), parent=control)


def build_param_index(catalog: dict) -> dict:
    """Map every param id to its definition, across the whole catalog.

    A few enhancements use a param defined on their parent or a sibling
    (for example ia-13.3 uses ia-13_odp.01), so a per-control lookup is not enough.
    """
    index = {}
    for group in catalog["groups"]:
        for control, _ in walk_controls(group.get("controls", [])):
            for param in control.get("params", []):
                index[param["id"]] = param
    return index


def render_param(param: dict, params: dict) -> str:
    """Turn a param into the bracketed text used in the published SP 800-53."""
    if "select" in param:
        select = param["select"]
        # Choices can contain their own inserts ("lock the account for {{ insert: ... }}"),
        # so resolve them recursively. Choices also carry trailing spaces; strip them.
        choices = [resolve_inserts(c, params).strip() for c in select["choice"]]
        # No "how-many" means pick exactly one.
        if select.get("how-many") == "one-or-more":
            prefix = "Selection (one or more)"
        else:
            prefix = "Selection"
        return f"[{prefix}: {'; '.join(choices)}]"
    label = param["label"]
    # Most labels are bare ("frequency"), but some already start with
    # "organization-defined" ("organization-defined personnel or roles").
    if not label.startswith("organization-defined"):
        label = f"organization-defined {label}"
    return f"[{label}]"


def resolve_inserts(text: str, params: dict) -> str:
    return INSERT_RE.sub(lambda m: render_param(params[m.group(1)], params), text)


def clean(text: str, params: dict) -> str:
    # Resolve inserts first: some param labels contain links too ("[AU-2a.](#au-2_smt.a)").
    return LINK_RE.sub(r"\1", resolve_inserts(text, params)).strip()


def statement_lines(part: dict, params: dict, depth: int = 0) -> list[str]:
    """Walk a statement part and its nested item parts, keeping labels (a., 1., (a)).

    Indent two spaces per level so the result reads like the printed control.
    """
    lines = []
    for item in part.get("parts", []):
        if item["name"] != "item":
            continue
        label = prop(item, "label") or ""
        prose = clean(item.get("prose", ""), params)
        lines.append("  " * depth + f"{label} {prose}".strip())
        lines.extend(statement_lines(item, params, depth + 1))
    return lines


def find_part(control: dict, name: str) -> dict | None:
    # Controls also have "assessment-objective" and "assessment-method" parts
    # (from SP 800-53A). We only keep statement and guidance.
    for part in control.get("parts", []):
        if part["name"] == name:
            return part
    return None


def control_text(label: str, title: str, control: dict, params: dict) -> str:
    lines = [f"{label} {title}"]

    statement = find_part(control, "statement")
    if statement:
        # A statement has prose, items, or both ("Disable accounts when the accounts:" + (a)..(d)).
        intro = clean(statement.get("prose", ""), params)
        lines.append(f"Statement: {intro}".rstrip())
        lines.extend(statement_lines(statement, params))

    guidance = find_part(control, "guidance")
    if guidance and guidance.get("prose"):
        lines.append(f"Guidance: {clean(guidance['prose'], params)}")

    return "\n".join(lines)


# Withdrawn controls link to where their content went: rel "incorporated-into" or "moved-to".
LINK_WORDS = {"incorporated-into": "incorporated into", "moved-to": "moved to"}


def withdrawn_record(label: str, title: str, control: dict, labels: dict, families: dict) -> tuple[str, list[str]]:
    """Return (text, replaced_by) for a withdrawn control.

    Most links point to a control ("#ac-2"). Two do not: ac-2.10 points to a statement
    item ("#ac-2_smt.k", published as "AC-2k") and sa-12 to a whole family ("#sr").
    Two withdrawn controls have no links, only a one-line statement.
    """
    targets = {}  # rel -> list of names, in catalog order
    replaced_by = []  # control IDs that retrieval can look up
    for link in control.get("links", []):
        if link["rel"] not in LINK_WORDS:
            continue
        ref = link["href"].lstrip("#")
        control_ref, _, item = ref.partition("_smt.")
        if control_ref in labels:
            name = labels[control_ref] + item  # "AC-2" or "AC-2k"
            replaced_by.append(labels[control_ref])
        elif ref in families:
            name = f"the {families[ref]} family"
        else:
            name = ref
        targets.setdefault(link["rel"], []).append(name)

    if targets:
        reason = "; ".join(f"{LINK_WORDS[rel]} {', '.join(names)}" for rel, names in targets.items())
    else:
        statement = find_part(control, "statement")
        reason = statement.get("prose", "") if statement else ""
    text = f"{label} {title}\nWithdrawn: {reason.rstrip('.')}."
    return text, list(dict.fromkeys(replaced_by))


def parse(catalog: dict) -> tuple[list[dict], int]:
    """Return (records, number of withdrawn controls among them).

    Withdrawn controls get a small record that says where their content went, so a
    question about one (AC-13) can be answered from the controls that replaced it.
    """
    params = build_param_index(catalog)
    labels = {
        control["id"]: prop(control, "label")
        for group in catalog["groups"]
        for control, _ in walk_controls(group.get("controls", []))
    }
    families = {group["id"]: f"{prop(group, 'label')} ({group['title']})" for group in catalog["groups"]}
    records = []
    withdrawn = 0

    for group in catalog["groups"]:
        family = prop(group, "label")  # "AC"
        for control, parent in walk_controls(group.get("controls", [])):
            label = prop(control, "label")  # "AC-2" or "SC-7(5)"
            if is_withdrawn(control):
                withdrawn += 1
                text, replaced_by = withdrawn_record(label, control["title"], control, labels, families)
            else:
                text, replaced_by = control_text(label, control["title"], control, params), []
            records.append({
                "id": label,
                "oscal_id": control["id"],
                "family": family,
                "family_title": group["title"],
                "title": control["title"],
                "parent": prop(parent, "label") if parent else None,
                "enhancement": parent is not None,
                "withdrawn": is_withdrawn(control),
                "replaced_by": replaced_by,  # control IDs a withdrawn control points to
                "text": text,
            })

    return records, withdrawn


def main() -> int:
    if not CATALOG_PATH.exists():
        print(f"Missing {CATALOG_PATH}. Run: python3 -m app.download", file=sys.stderr)
        return 1

    records, withdrawn = parse(load_catalog())

    # JSONL: one JSON object per line. ensure_ascii=False keeps "—" readable.
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        for record in records:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    print(f"Wrote {len(records)} chunks to {OUTPUT_PATH} ({withdrawn} of them withdrawn)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
