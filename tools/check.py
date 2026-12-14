"""Check the whole quiz: references, reachability, ties and archetypes.

Usage: python check.py data/quiz.json
Exit code 1 if there are errors or unreachable results (used by the GitHub Action).
"""
import json
import random
import sys
from collections import Counter, defaultdict

NEVER = "bel-time-never"


def load(path):
    d = json.load(open(path))
    items = [i for s in d["sections"] if s["kind"] in ("beliefs", "trust", "topic") for i in s["items"]]
    return d, items


def index(items):
    """badge -> {tree, parents, depth, premise}. Grid rows count as separate questions."""
    info, errors = {}, []

    def add(badge, tree, parent, depth, premise):
        prev = info.get(badge)
        if prev and prev["tree"] != tree:
            errors.append(f"badge {badge} used in two questions ({prev['tree']}, {tree})")
        entry = prev or {"tree": tree, "parents": set(), "depth": depth, "premise": premise}
        if parent:
            entry["parents"].add(parent)
        info[badge] = entry

    for it in items:
        if it["type"] == "grid":
            for r in it["rows"]:
                for c in it["cols"]:
                    add(f"{r['id']}-{c['key']}", f"{it['id']}:{r['id']}", None, 1, False)
        elif it["type"] == "tree":
            for o in it["options"]:
                add(o["badge"], it["id"], None, 1, it.get("premise", False))
                for s in o.get("options", []):
                    add(s["badge"], it["id"], o["badge"], 2, it.get("premise", False))
    return info, errors


def alts(req):
    return req.split("/")


def expand(badges, info):
    out = set(badges)
    for b in badges:
        if len(info[b]["parents"]) == 1:
            out |= info[b]["parents"]
    return out


def score(ideo, held, info):
    req = ideo["required"]
    got = sum(any(a in held for a in alts(r)) for r in req)
    exact = got == len(req)
    spec = sum(info[alts(r)[0]]["depth"] for r in req) if exact else 0
    opt = sum(b in held for b in ideo["optional"])
    if NEVER in held and any(info[alts(r)[0]]["premise"] for r in req):
        return (0, got / len(req) / 2, 0, opt)  # rests on a future the respondent doesn't expect
    return (int(exact), got / len(req), spec, opt)


SHRINK = 3  # pulls short archetypes toward zero so 4 of 4 doesn't beat 7 of 8


def arch_score(a, held):
    hit = sum(any(x in held for x in alts(b)) for b in a["plus"])
    return (hit - sum(b in held for b in a["minus"])) / (len(a["plus"]) + SHRINK) + hit / 1000


def coverage(a, held):
    return sum(any(x in held for x in alts(b)) for b in a["plus"]) / len(a["plus"])


def contradiction(a, held, info, answered):
    """How strongly the respondent's firm answers go against archetype a."""
    against = sum(b in held for b in a["minus"])
    against += sum(1 for r in a["plus"] if info[alts(r)[0]]["tree"] in answered and not any(x in held for x in alts(r)))
    return against / (len(a["plus"]) + len(a["minus"]) + SHRINK)


OPP_MIN, OPP_MARGIN = 0.25, 0.05


def opposition(a, held, info, answered):
    """Disagreement minus agreement: positive when the respondent mostly answers against archetype a."""
    agree = sum(any(x in held for x in alts(b)) for b in a["plus"])
    return contradiction(a, held, info, answered) - agree / (len(a["plus"]) + len(a["minus"]) + SHRINK)


def umbrella_result(d, held, info):
    archs = {a["id"]: a for a in d["archetypes"]}
    answered = {info[b]["tree"] for b in held if not b.startswith("nx-")}
    best = max(d["umbrellas"], key=lambda u: max(arch_score(archs[m], held) for m in u["members"]))
    ranked = sorted(best["members"], key=lambda m: arch_score(archs[m], held), reverse=True)
    m1, m2 = archs[ranked[0]], archs[ranked[1]]
    named = coverage(m1, held) >= 0.6 and arch_score(m1, held) - arch_score(m2, held) >= 0.05
    ranked_opp = sorted((max(opposition(archs[m], held, info, answered) for m in u["members"]), u["id"])
                        for u in d["umbrellas"] if u is not best)[::-1]
    (s1, o1), (s2, _) = ranked_opp[0], ranked_opp[1]
    return best["id"], (m1["id"] if named else None), (o1 if s1 >= OPP_MIN and s1 - s2 >= OPP_MARGIN else None)


def ideal(badges, info):
    chosen = {}
    for b in badges:
        b = alts(b)[0]
        chosen.setdefault(info[b]["tree"], b)
    return expand(chosen.values(), info)


def visible(it, picks):
    if "if" in it and not any(b in picks for b in it["if"]):
        return False
    if "unless" in it and any(b in picks for b in it["unless"]):
        return False
    return True


def main(path):
    d, items = load(path)
    info, errors = index(items)
    ideos, archs = d["ideologies"], d["archetypes"]
    warnings = []

    for i in ideos:
        for r in i["required"] + i["optional"]:
            for b in alts(r):
                if b not in info:
                    errors.append(f"ideology {i['id']}: unknown badge {b}")
        trees = [info[alts(r)[0]]["tree"] for r in i["required"] if alts(r)[0] in info]
        if len(trees) != len(set(trees)):
            errors.append(f"ideology {i['id']}: two required answers in one question")
    for a in archs:
        for r in a["plus"] + a["minus"]:
            for b in alts(r):
                if b not in info:
                    errors.append(f"archetype {a['id']}: unknown badge {b}")
        seen = defaultdict(list)
        for r in a["plus"]:
            b = alts(r)[0]
            if b in info:
                seen[info[b]["tree"]].append(b)
        for tree, bs in seen.items():
            leaves = [b for b in bs if not any(b in info[x]["parents"] for x in bs)]
            if len(leaves) > 1:
                warnings.append(f"archetype {a['id']}: {bs} answer the same question, so no one can hold both")
    for it in items:
        for key in ("if", "unless"):
            for b in it.get(key, []):
                if b not in info:
                    errors.append(f"question {it['id']}: condition on unknown badge {b}")
    errors += [f"duplicate ideology id {k}" for k, v in Counter(i["id"] for i in ideos).items() if v > 1]
    if errors:
        print("ERRORS:\n  " + "\n  ".join(errors))
        return 1

    single = [i for i in ideos if len(i["required"]) == 1]
    combos = [i for i in ideos if len(i["required"]) > 1]
    names = defaultdict(list)
    for i in single:
        names[i["required"][0]].append(i["id"])
    warnings += [f"answer {b} has two names: {ids}" for b, ids in names.items() if len(ids) > 1]
    print(f"{len(single)} named answers, {len(combos)} combination worldviews, {len(archs)} archetypes\n")

    print("=== Combinations: does each win on its own ideal answers? ===")
    problems = []
    for i in combos:
        held = ideal(i["required"] + i["optional"], info)
        ranked = sorted(combos, key=lambda x: score(x, held, info), reverse=True)
        top, mine = score(ranked[0], held, info), score(i, held, info)
        tied = [x["id"] for x in ranked if score(x, held, info) == top and x["id"] != i["id"]]
        if mine != top:
            problems.append(f"{i['id']} loses to {ranked[0]['id']}")
        elif tied:
            problems.append(f"{i['id']} ties with {', '.join(tied)}")
    print("\n".join(problems) or "all combinations win on their own answers")

    print("\n=== Archetypes: does each come first on its own answers? ===")
    aprob = []
    for a in archs:
        held = ideal(a["plus"], info)
        best = max(archs, key=lambda x: arch_score(x, held))
        if best["id"] != a["id"]:
            aprob.append(f"{a['id']} loses to {best['id']}")
    print("\n".join(aprob) or "all archetypes come first on their own answers")
    problems += aprob

    print("\n=== Category labels: does each win in its section on its own answers? ===")
    lprob = []
    labels = d["labels"]
    for l in labels:
        held = ideal(l["required"] + l["optional"], info)
        pool = [x for x in labels if x["section"] == l["section"]]
        ranked = sorted(pool, key=lambda x: score(x, held, info), reverse=True)
        top = score(ranked[0], held, info)
        if score(l, held, info) != top:
            lprob.append(f"{l['id']} loses to {ranked[0]['id']}")
        elif [x for x in ranked if score(x, held, info) == top and x is not l]:
            lprob.append(f"{l['id']} ties")
    print("\n".join(lprob) or f"all {len(labels)} labels win in their sections")
    problems += lprob

    umb_members = [m for u in d["umbrellas"] for m in u["members"]]
    if sorted(umb_members) != sorted(a["id"] for a in archs):
        problems.append("every archetype must sit in exactly one umbrella")

    print("\n=== 5,000 random respondents ===")
    random.seed(1)
    cwins, awins, exact, lengths, named = Counter(), Counter(), 0, [], []
    uwins, subnamed, oppfound = Counter(), 0, 0
    lexact = Counter()
    for _ in range(5000):
        picks, deep, clicks = [], random.random() < 0.5, 0
        for it in items:
            if not visible(it, picks):
                continue
            if it["type"] == "grid":
                picks += [f"{r['id']}-{random.choice(it['cols'])['key']}" for r in it["rows"]]
                clicks += len(it["rows"])
                continue
            if it["type"] == "gate":
                deep = random.random() < 0.5
                continue
            if it["type"] != "tree" or (it.get("deep") and not deep):
                continue
            o = random.choice(it["options"])
            picks.append(o["badge"]); clicks += 1
            if o.get("options"):
                clicks += 1
                if not (it["skip"] and random.random() < 0.2):
                    picks.append(random.choice(o["options"])["badge"])
        lengths.append(clicks)
        held = set(picks)
        named.append(sum(i["required"][0] in held for i in single))
        best = max(combos, key=lambda x: score(x, held, info))
        cwins[best["id"]] += 1
        exact += score(best, held, info)[0]
        awins[max(archs, key=lambda x: arch_score(x, held))["id"]] += 1
        u, sub, opp = umbrella_result(d, held, info)
        uwins[u] += 1; subnamed += sub is not None; oppfound += opp is not None
        for sec in {l["section"] for l in labels}:
            pool = [x for x in labels if x["section"] == sec]
            lexact[sec] += score(max(pool, key=lambda x: score(x, held, info)), held, info)[0]
    print(f"umbrellas: {dict(uwins.most_common())}")
    print(f"subtype named for {subnamed / 50:.0f}%")
    print("category label exact match by section: " + ", ".join(f"{k.split('. ')[-1][:14]} {v / 50:.0f}%" for k, v in sorted(lexact.items())))
    print(f"named answers per respondent: median {sorted(named)[2500]}")
    print(f"overall match exact for {exact / 50:.1f}% of random respondents")
    print(f"combinations never top: {[i['id'] for i in combos if not cwins[i['id']]] or 'none'}")
    print(f"archetypes never first: {[a['id'] for a in archs if not awins[a['id']]] or 'none'}")
    print(f"clicks per respondent: {min(lengths)}-{max(lengths)}, median {sorted(lengths)[2500]}")

    used = {b for i in ideos for r in i["required"] + i["optional"] for b in alts(r)}
    used |= {b for a in archs for r in a["plus"] + a["minus"] for b in alts(r)}
    used |= {b for l in d["labels"] for r in l["required"] + l["optional"] for b in alts(r)}
    unused = [b for b in info if b not in used and not b.startswith(("g-", "nx-", "later-same", "loc-"))]
    print(f"\nanswers no ideology or archetype uses: {len(unused)}")
    if warnings:
        print("\nWARNINGS:\n  " + "\n  ".join(warnings))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
