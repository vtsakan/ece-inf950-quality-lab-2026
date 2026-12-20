"""Φτιάχνει το δίκτυο Petri για διεργασίες που δεσμεύουν πόρους με σειρά, σε JSON για το petri.py.

Κάθε διεργασία δεσμεύει τους πόρους της έναν έναν, με τη σειρά που γράφεται,
εκτελείται, και μετά τους απελευθερώνει όλους μαζί. Κάθε πόρος έχει ένα τεκμήριο
(κλειδαριά), εκτός αν δοθεί άλλη χωρητικότητα.

Χρήση:
    python make_net.py A=DB,Log B=Log,DB > opposite.json
    python make_net.py A=DB,Log B=DB,Log C=Log,DB > three.json
    python make_net.py A=room,student B=student,room --once > once.json
    python make_net.py A=DB,Log B=DB,Log --capacity DB=2 > two_db.json

--once: κάθε διεργασία τρέχει μία φορά και καταλήγει στη θέση done_<διεργασία>,
        που δηλώνεται ως σκόπιμη τελική κατάσταση. Χωρίς αυτό, η διεργασία
        επιστρέφει στην αρχή και ξαναρχίζει.

Για ό,τι δεν περιγράφεται έτσι (π.χ. μια διεργασία που καλεί άλλη ενώ κρατά
κλειδαριά, ή κλειδαριά που δεν επιτρέπει ξανά-κλείδωμα από την ίδια διεργασία),
γράψτε ή συμπληρώστε το JSON με το χέρι: ο μορφότυπος περιγράφεται στο petri.py.
"""

from __future__ import annotations

import argparse
import json
import sys


def build(procs: dict[str, list[str]], once: bool = False, capacity: dict[str, int] | None = None) -> dict:
    capacity = capacity or {}
    resources = sorted({r for seq in procs.values() for r in seq})
    places: dict[str, int] = {f"free_{r}": capacity.get(r, 1) for r in resources}
    transitions: dict[str, dict] = {}
    invariants = []
    holders: dict[str, list[str]] = {r: [] for r in resources}   # σε ποιες θέσεις κρατιέται κάθε πόρος
    for p, seq in procs.items():
        places[f"idle_{p}"] = 1
        prev = f"idle_{p}"
        held: list[str] = []
        for r in seq:
            tname = f"{p}_lock_{r}" if r not in held else f"{p}_lock_{r}_{len(held) + 1}"   # ίδιος πόρος δεύτερη φορά
            held.append(r)
            nxt = f"{p}_has_" + "_".join(held) if len(held) < len(seq) else f"run_{p}"
            places.setdefault(nxt, 0)
            for h in held:
                holders[h].append(nxt)
            transitions[tname] = {"in": {prev: 1, f"free_{r}": 1}, "out": {nxt: 1}}
            prev = nxt
        end = f"done_{p}" if once else f"idle_{p}"
        places.setdefault(end, 0)
        released: dict[str, int] = {}
        for r in seq:
            released[f"free_{r}"] = released.get(f"free_{r}", 0) + 1
        transitions[f"{p}_release"] = {"in": {f"run_{p}": 1}, "out": {end: 1, **released}}
    for r in resources:
        invariants.append({"name": f"ο πόρος {r} δεν δίνεται σε περισσότερους από {capacity.get(r, 1)}",
                           "places": [f"free_{r}", *holders[r]], "equals": capacity.get(r, 1)})
    net = {
        "name": " · ".join(f"{p}: {' → '.join(seq)}" for p, seq in procs.items()) + (" (μία φορά)" if once else ""),
        "places": places,
        "transitions": transitions,
        "invariants": invariants,
    }
    if once:
        net["final"] = [{f"done_{p}": 1 for p in procs}]
    return net


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Δίκτυο Petri για διεργασίες που δεσμεύουν πόρους με σειρά")
    ap.add_argument("procs", nargs="+", help="π.χ. A=DB,Log")
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--capacity", nargs="*", default=[], help="π.χ. DB=2")
    args = ap.parse_args(argv)
    procs = {}
    for spec in args.procs:
        name, _, seq = spec.partition("=")
        if not name or not seq:
            ap.error(f"μη έγκυρη διεργασία: {spec}")
        procs[name] = [s.strip() for s in seq.split(",") if s.strip()]
    capacity = {k: int(v) for k, _, v in (c.partition("=") for c in args.capacity)}
    json.dump(build(procs, args.once, capacity), sys.stdout, ensure_ascii=False, indent=2)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
