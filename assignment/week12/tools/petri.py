"""Γράφος προσβασιμότητας ενός δικτύου Petri: καταστάσεις, νεκρά markings, φράγματα, αναλλοίωτες.

Χρήση:
    python petri.py δίκτυο.json
    python petri.py δίκτυο.json --dot reach.dot        # ο γράφος προσβασιμότητας σε Graphviz
    python petri.py δίκτυο.json --net-dot net.dot      # το ίδιο το δίκτυο σε Graphviz
    python petri.py δίκτυο.json --json αποτέλεσμα.json # τα αποτελέσματα για την αναφορά

Το δίκτυο γράφεται σε JSON (παράδειγμα στο labs/week12/nets/):

    {
      "name": "...",
      "places": {"idle_A": 1, "free_room": 1, ...},          θέσεις και αρχικά τεκμήρια
      "transitions": {
        "lock_room_A": {"in": {"idle_A": 1, "free_room": 1},  θέσεις εισόδου και βάρη τόξων
                        "out": {"has_room_A": 1}},            θέσεις εξόδου και βάρη τόξων
        ...
      },
      "final": [{"done_A": 1, "done_B": 1}],                  (προαιρετικό) σκόπιμες τελικές καταστάσεις
      "invariants": [                                          (προαιρετικό) ιδιότητες που πρέπει να ισχύουν
        {"name": "αμοιβαίος αποκλεισμός", "places": ["crit_A", "crit_B"], "at_most": 1}
      ]
    }

Τόξο ανάγνωσης: μια μετάβαση που ελέγχει μια θέση χωρίς να την αλλάζει (π.χ. ο
έλεγχος «η ώρα είναι ελεύθερη» χωρίς κλειδαριά) έχει τη θέση και στο "in" και
στο "out", με το ίδιο βάρος.

Ένα νεκρό marking (καμία μετάβαση ενεργή) είναι αδιέξοδο, εκτός αν ταιριάζει με
κάποιο από τα "final": ένα "final" ταιριάζει όταν κάθε θέση του έχει ακριβώς τα
τεκμήρια που γράφει. Για κάθε αδιέξοδο και κάθε παραβίαση αναλλοίωτης τυπώνεται
η συντομότερη ακολουθία μεταβάσεων που οδηγεί εκεί.

Μόνο βιβλιοθήκη της Python· τρέχει σε Windows, macOS και Linux.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import deque
from pathlib import Path

Marking = tuple[tuple[str, int], ...]


def load(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        net = json.load(fh)
    places = net.get("places", {})
    for t, arcs in net.get("transitions", {}).items():
        for side in ("in", "out"):
            for p, w in arcs.get(side, {}).items():
                if p not in places:
                    sys.exit(f"Σφάλμα: η μετάβαση {t} αναφέρει τη θέση {p}, που δεν ορίζεται στο 'places'.")
                if not isinstance(w, int) or w < 1:
                    sys.exit(f"Σφάλμα: το τόξο {t}/{p} πρέπει να έχει θετικό ακέραιο βάρος.")
    return net


def key(m: dict[str, int]) -> Marking:
    return tuple(sorted((p, n) for p, n in m.items() if n))


def enabled(net: dict, m: dict[str, int]) -> list[str]:
    return [t for t, a in net["transitions"].items() if all(m.get(p, 0) >= w for p, w in a.get("in", {}).items())]


def fire(net: dict, m: dict[str, int], t: str) -> dict[str, int]:
    a = net["transitions"][t]
    m = dict(m)
    for p, w in a.get("in", {}).items():
        m[p] -= w
    for p, w in a.get("out", {}).items():
        m[p] = m.get(p, 0) + w
    return {p: n for p, n in m.items() if n}


def is_final(net: dict, m: dict[str, int]) -> bool:
    return any(all(m.get(p, 0) == n for p, n in f.items()) for f in net.get("final", []))


def broken(net: dict, m: dict[str, int]) -> list[str]:
    out = []
    for inv in net.get("invariants", []):
        s = sum(m.get(p, 0) for p in inv["places"])
        if "at_most" in inv and s > inv["at_most"]:
            out.append(inv.get("name", "+".join(inv["places"])) + f" (άθροισμα {s} > {inv['at_most']})")
        if "equals" in inv and s != inv["equals"]:
            out.append(inv.get("name", "+".join(inv["places"])) + f" (άθροισμα {s} ≠ {inv['equals']})")
    return out


def explore(net: dict, max_states: int = 200_000) -> dict:
    m0 = {p: n for p, n in net["places"].items() if n}
    seen: dict[Marking, dict[str, int]] = {key(m0): m0}
    parent: dict[Marking, tuple[Marking, str] | None] = {key(m0): None}
    queue = deque([m0])
    edges: list[tuple[Marking, str, Marking]] = []
    dead, finals, violations = [], [], []
    bound = {p: n for p, n in m0.items()}
    truncated = False
    while queue:
        m = queue.popleft()
        k = key(m)
        for msg in broken(net, m):
            violations.append((k, msg))
        ts = enabled(net, m)
        if not ts:
            (finals if is_final(net, m) else dead).append(k)
        for t in ts:
            n = fire(net, m, t)
            nk = key(n)
            edges.append((k, t, nk))
            if nk not in seen:
                if len(seen) >= max_states:
                    truncated = True
                    continue
                seen[nk] = n
                parent[nk] = (k, t)
                for p, c in n.items():
                    bound[p] = max(bound.get(p, 0), c)
                queue.append(n)
    return {"seen": seen, "parent": parent, "edges": edges, "dead": dead, "finals": finals,
            "violations": violations, "bound": bound, "truncated": truncated}


def path_to(parent: dict, k: Marking) -> list[str]:
    seq = []
    while parent[k] is not None:
        k, t = parent[k]
        seq.append(t)
    return list(reversed(seq))


def fmt(k: Marking) -> str:
    return "{" + ", ".join(p if n == 1 else f"{p}×{n}" for p, n in k) + "}"


def to_dot_reach(res: dict, net: dict) -> str:
    ids = {k: f"S{i}" for i, k in enumerate(res["seen"])}
    dead = set(res["dead"])
    lines = ["digraph reach {", "  rankdir=TB; node [shape=box, fontname=Helvetica, fontsize=10]; edge [fontname=Helvetica, fontsize=9];"]
    for k, i in ids.items():
        style = ', style=filled, fillcolor="#f6d3c0"' if k in dead else ""
        label = i + "\\n" + "\\n".join(p if n == 1 else f"{p}×{n}" for p, n in k)
        lines.append(f'  {i} [label="{label}"{style}];')
    for a, t, b in res["edges"]:
        if a in ids and b in ids:
            lines.append(f'  {ids[a]} -> {ids[b]} [label="{t}", fontsize=9];')
    lines.append("}")
    return "\n".join(lines)


def to_dot_net(net: dict) -> str:
    lines = ["digraph net {", "  rankdir=TB; node [fontname=Helvetica, fontsize=10]; edge [fontname=Helvetica, fontsize=9];"]
    for p, n in net["places"].items():
        tok = "●" * n if n <= 3 else str(n)
        lines.append(f'  "{p}" [shape=circle, label="{p}\\n{tok}"];')
    for t, a in net["transitions"].items():
        lines.append(f'  "{t}" [shape=box, style=filled, fillcolor="#333333", fontcolor=white, height=0.2];')
        for p, w in a.get("in", {}).items():
            lines.append(f'  "{p}" -> "{t}"' + (f' [label="{w}"]' if w > 1 else "") + ";")
        for p, w in a.get("out", {}).items():
            lines.append(f'  "{t}" -> "{p}"' + (f' [label="{w}"]' if w > 1 else "") + ";")
    lines.append("}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Γράφος προσβασιμότητας δικτύου Petri")
    ap.add_argument("net", help="αρχείο JSON με το δίκτυο")
    ap.add_argument("--max-states", type=int, default=200_000)
    ap.add_argument("--dot", help="γράφει τον γράφο προσβασιμότητας σε αρχείο Graphviz")
    ap.add_argument("--net-dot", help="γράφει το δίκτυο σε αρχείο Graphviz")
    ap.add_argument("--json", help="γράφει τα αποτελέσματα σε JSON")
    ap.add_argument("--states", action="store_true", help="τυπώνει όλες τις καταστάσεις")
    args = ap.parse_args(argv)

    net = load(args.net)
    res = explore(net, args.max_states)
    name = net.get("name", Path(args.net).stem)
    print(f"Δίκτυο: {name}")
    print(f"  θέσεις {len(net['places'])}, μεταβάσεις {len(net['transitions'])}")
    print(f"  καταστάσεις (markings) {len(res['seen'])}, ακμές {len(res['edges'])}"
          + ("  [ΠΕΡΙΚΟΠΗΚΕ: αυξήστε το --max-states]" if res["truncated"] else ""))
    print(f"  μέγιστα τεκμήρια ανά θέση: {max(res['bound'].values(), default=0)}"
          + ("  (1-φραγμένο, ασφαλές)" if max(res["bound"].values(), default=0) <= 1 else ""))
    if args.states:
        for i, k in enumerate(res["seen"]):
            print(f"    S{i}: {fmt(k)}")
    if res["finals"]:
        print(f"  σκόπιμες τελικές καταστάσεις: {len(res['finals'])}")
    if res["dead"]:
        print(f"  ΑΔΙΕΞΟΔΑ (νεκρά markings): {len(res['dead'])}")
        for k in res["dead"]:
            print(f"    {fmt(k)}")
            print(f"      διαδρομή: {' → '.join(path_to(res['parent'], k)) or '(αρχική κατάσταση)'}")
    else:
        print("  αδιέξοδα: κανένα")
    never = sorted(set(net["transitions"]) - {t for _, t, _ in res["edges"]})
    if never:
        print(f"  μεταβάσεις που δεν ενεργοποιούνται ποτέ: {', '.join(never)}")
    if net.get("invariants"):
        if res["violations"]:
            first: dict[str, Marking] = {}
            for k, msg in res["violations"]:
                first.setdefault(msg.split(" (")[0], k)
            print(f"  ΠΑΡΑΒΙΑΣΕΙΣ ΑΝΑΛΛΟΙΩΤΩΝ: {len(res['violations'])} καταστάσεις")
            for inv, k in first.items():
                print(f"    {inv}: π.χ. {fmt(k)}")
                print(f"      διαδρομή: {' → '.join(path_to(res['parent'], k))}")
        else:
            print(f"  αναλλοίωτες: ισχύουν και οι {len(net['invariants'])} σε όλες τις καταστάσεις")

    if args.dot:
        Path(args.dot).write_text(to_dot_reach(res, net), encoding="utf-8")
    if args.net_dot:
        Path(args.net_dot).write_text(to_dot_net(net), encoding="utf-8")
    if args.json:
        Path(args.json).write_text(json.dumps({
            "name": name, "states": len(res["seen"]), "edges": len(res["edges"]),
            "deadlocks": [{"marking": dict(k), "path": path_to(res["parent"], k)} for k in res["dead"]],
            "finals": [dict(k) for k in res["finals"]],
            "violations": [{"marking": dict(k), "invariant": msg} for k, msg in res["violations"]],
            "never_enabled": never, "max_tokens": res["bound"], "truncated": res["truncated"],
        }, ensure_ascii=False, indent=2), encoding="utf-8")
    return 1 if res["dead"] or res["violations"] else 0


if __name__ == "__main__":
    sys.exit(main())
