"""Check that every ideology in a topic file can come out as someone's top match.

Usage: python check_reachability.py path/to/topic.json
"""
import json
import random
import sys
from collections import Counter


def load(path):
    with open(path) as f:
        return json.load(f)


def index_trees(data):
    """Map each badge to (tree id, parent badge or None, depth)."""
    info = {}
    groups = data["trees"] + data["beliefs"] + data["trust"]
    for tree in groups:
        for opt in tree["options"]:
            info[opt["badge"]] = (tree["id"], None, 1)
            for sub in opt.get("options", []):
                # a leaf shared by several parents has no single parent
                prev = info.get(sub["badge"])
                parent = opt["badge"] if prev is None or prev[1] == opt["badge"] else None
                info[sub["badge"]] = (tree["id"], parent, 2)
    return info, groups


def expand(badges, info):
    """A leaf badge also grants its parent badge."""
    out = set(badges)
    for b in badges:
        parent = info[b][1]
        if parent:
            out.add(parent)
    return out


def score(ideology, held, info):
    req = ideology["required"]
    got = sum(1 for b in req if b in held)
    exact = got == len(req)
    opt = sum(1 for b in ideology["optional"] if b in held)
    specificity = sum(info[b][2] for b in req) if exact else 0
    # A more specific exact match (more or deeper required badges) beats one
    # that merely shares more optional badges.
    return (1 if exact else 0, got / len(req), specificity, opt)


def ideal_answers(ideology, info):
    """One answer per tree: the deepest required badge, else an optional one."""
    chosen, problems = {}, []
    for kind in ("required", "optional"):
        for b in ideology[kind]:
            tree = info[b][0]
            if tree in chosen:
                if kind == "required" and chosen[tree][1] == "required":
                    if info[b][1] != chosen[tree][0] and info[chosen[tree][0]][1] != b:
                        problems.append(f"two required answers in tree '{tree}'")
                continue
            # prefer a leaf; if the badge is a parent, pick its first child
            chosen[tree] = (b, kind)
    return expand([b for b, _ in chosen.values()], info), problems


def main(path):
    data = load(path)
    info, groups = index_trees(data)
    ideos = data["ideologies"]

    for ideo in ideos:
        for b in ideo["required"] + ideo["optional"]:
            if b not in info:
                print(f"UNKNOWN BADGE {b} in {ideo['id']}")

    print("=== Ideal-answer check (is each ideology the top match for its own ideal answers?) ===")
    fails = 0
    for ideo in ideos:
        held, problems = ideal_answers(ideo, info)
        same_h = [i for i in ideos if ideo["horizon"][0] in i["horizon"]]
        ranked = sorted(same_h, key=lambda i: score(i, held, info), reverse=True)
        top = score(ranked[0], held, info)
        mine = score(ideo, held, info)
        tied = [i["id"] for i in ranked if score(i, held, info) == top and i["id"] != ideo["id"]]
        if problems:
            status = "CONFLICT: " + "; ".join(problems)
            fails += 1
        elif mine != top:
            status = f"LOSES to {ranked[0]['id']}"
            fails += 1
        elif tied:
            status = f"TIED with {', '.join(tied)}"
            fails += 1
        else:
            status = "ok"
        print(f"{ideo['id']:24s} {status}")
    print(f"\n{len(ideos) - fails}/{len(ideos)} ideologies reachable without ties\n")

    print("=== Random-respondent check (10,000 random answer sets) ===")
    random.seed(0)
    wins = {"N": Counter(), "M": Counter()}
    exact_counts = Counter()
    for _ in range(10000):
        picks = []
        for tree in groups:
            opt = random.choice(tree["options"])
            picks.append(opt["badge"])
            if opt.get("options"):
                picks.append(random.choice(opt["options"])["badge"])
        held = expand(picks, info)
        for h in ("N", "M"):
            pool = [i for i in ideos if h in i["horizon"]]
            best = max(pool, key=lambda i: score(i, held, info))
            wins[h][best["id"]] += 1
            if score(best, held, info)[0]:
                exact_counts[h] += 1
    for h in ("N", "M"):
        pool = [i["id"] for i in ideos if h in i["horizon"]]
        never = [i for i in pool if wins[h][i] == 0]
        print(f"Horizon {h}: exact match for {exact_counts[h] / 100:.1f}% of random respondents")
        print(f"  most common: {wins[h].most_common(4)}")
        print(f"  never the top match: {never or 'none'}")

    used = {b for i in ideos for b in i["required"] + i["optional"]}
    unused = [b for b in info if b not in used and not b.startswith(("most-", "least-"))]
    print(f"\nAnswers no ideology uses: {unused or 'none'}")


if __name__ == "__main__":
    main(sys.argv[1])
