"""Parse the plain-text quiz content into one JSON file.

Format (one item per line; a line starting with '#' is a comment):

  SECTION <name> | <kind>            kind: beliefs, trust or topic
  TREE <id> <horizon> [skip] [deep] [if=<badge>] | <question>
  - <badge> | <answer>                          a first-level answer
  - <badge> | <answer> >> <follow-up question>  an answer with a follow-up
    - <badge> | <answer>                        a follow-up answer (indented)
  GATE <id> | <question>                        "go deeper?" yes/no; skips 'deep' trees on no
  GRID <id> | <question>                        a grid: each row gets one column
  COLS <key>: <label>; <key>: <label>           the grid's columns
  - <row> | <label>                             a grid row; its badge is <row>-<key>

Tree flags: skip, deep, premise (assumes transformative AI; gets an "I don't expect this" answer),
if=a,b (show only if any is held), unless=a,b (hide if any is held),
later=<tree> (a "should this change later?" follow-up to <tree>).
  IDEO <id> <horizons> | <name> | <description> | req a, b | opt c, d
  ARCH <id> | <name> | <description> | + a, b, c | - d, e
  LABEL <id> | <name> | <description> | req a/b, c | opt d    a category label for the current section
  UMB <id> | <name> | <description> | <archetype>, <archetype>, ...   an umbrella over archetypes

Horizons: N near-term, M mid-term, L long-term, '-' for beliefs and trust.
'skip' adds "No view / skip" to the tree's follow-up questions.

Usage: python parse.py content/*.txt > data/quiz.json
"""
import json
import sys


def split(line):
    return [p.strip() for p in line.split("|")]


def parse(paths):
    sections, ideologies, archetypes, umbrellas, labels = [], [], [], [], []
    section = tree = parent = grid = None
    for path in paths:
        for n, raw in enumerate(open(path, encoding="utf-8"), 1):
            line = raw.rstrip()
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            where = f"{path}:{n}"
            s = line.strip()
            if s.startswith("SECTION "):
                name, kind = split(s[8:])
                section = {"name": name, "kind": kind, "items": []}
                sections.append(section)
            elif s.startswith("TREE "):
                head, question = split(s[5:])
                parts = head.split()
                tree = {"type": "tree", "id": parts[0], "horizon": parts[1], "question": question,
                        "skip": "skip" in parts[2:], "deep": "deep" in parts[2:], "options": []}
                tree["premise"] = "premise" in parts[2:]
                for p in parts[2:]:
                    for key in ("if", "unless"):
                        if p.startswith(key + "="):
                            tree[key] = p[len(key) + 1:].split(",")
                    if p.startswith("later="):
                        tree["later"] = p[6:]
                section["items"].append(tree)
                grid = None
            elif s.startswith("GRID "):
                gid, question = split(s[5:])
                grid = {"type": "grid", "id": gid, "question": question, "cols": [], "rows": []}
                section["items"].append(grid)
                tree = None
            elif s.startswith("COLS "):
                for c in s[5:].split(";"):
                    key, label = c.split(":", 1)
                    grid["cols"].append({"key": key.strip(), "label": label.strip()})
            elif s.startswith("GATE "):
                gid, question = split(s[5:])
                section["items"].append({"type": "gate", "id": gid, "question": question})
                tree = None
            elif s.startswith("IDEO "):
                head, name, desc, req, opt = split(s[5:])
                iid, hz = head.split()
                assert req.startswith("req"), where
                ideologies.append({"id": iid, "horizon": hz, "name": name, "description": desc,
                                   "section": section["name"],
                                   "required": [b.strip() for b in req[3:].split(",") if b.strip()],
                                   "optional": [b.strip() for b in opt[3:].split(",") if b.strip()]})
            elif s.startswith("ARCH "):
                aid, name, desc, plus, minus = split(s[5:])
                archetypes.append({"id": aid, "name": name, "description": desc,
                                   "plus": [b.strip() for b in plus[1:].split(",") if b.strip()],
                                   "minus": [b.strip() for b in minus[1:].split(",") if b.strip()]})
            elif s.startswith("LABEL "):
                lid, name, desc, req, opt = split(s[6:])
                labels.append({"id": lid, "name": name, "description": desc, "section": section["name"],
                               "required": [b.strip() for b in req[3:].split(",") if b.strip()],
                               "optional": [b.strip() for b in opt[3:].split(",") if b.strip()]})
            elif s.startswith("UMB "):
                uid, name, desc, members = split(s[4:])
                umbrellas.append({"id": uid, "name": name, "description": desc,
                                  "members": [m.strip() for m in members.split(",") if m.strip()]})
            elif s.startswith("- ") and tree is None and grid is not None:
                rid, label = split(s[2:])
                grid["rows"].append({"id": rid, "label": label})
            elif s.startswith("- "):
                indent = len(raw) - len(raw.lstrip())
                badge, rest = s[2:].split("|", 1)
                label, _, follow = rest.partition(">>")
                opt = {"badge": badge.strip(), "label": label.strip()}
                if follow.strip():
                    opt["follow_up"] = follow.strip()
                    opt["options"] = []
                if indent == 0:
                    tree["options"].append(opt)
                    parent = opt
                else:
                    assert parent and "options" in parent, f"{where}: follow-up answer with no follow-up question"
                    parent["options"].append(opt)
            else:
                raise SystemExit(f"{where}: can't read line: {s}")
    # Premise trees end with an answer that rejects the premise.
    for sec in sections:
        for it in sec["items"]:
            if it.get("premise"):
                it["options"].append({"badge": "nx-" + it["id"], "label": "I don't expect this to happen"})
    return {"sections": sections, "ideologies": ideologies, "archetypes": archetypes, "umbrellas": umbrellas, "labels": labels}


if __name__ == "__main__":
    print(json.dumps(parse(sys.argv[1:]), ensure_ascii=False, indent=1))
