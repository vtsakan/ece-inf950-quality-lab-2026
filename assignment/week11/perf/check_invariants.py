"""Έλεγχος ορθότητας μετά από load test (Εβδομάδα 11).

    python studyroom/perf/check_invariants.py results/bookings.json

Ελέγχει στις ενεργές κρατήσεις (active, checked_in) ότι:
- δύο κρατήσεις της ίδιας αίθουσας δεν επικαλύπτονται·
- ο ίδιος φοιτητής δεν έχει δύο κρατήσεις που επικαλύπτονται·
- κανένας φοιτητής δεν έχει πάνω από 2 ώρες την ίδια ημέρα (ΚΡ3).
Προσθέστε τους δικούς σας κανόνες.
"""

import json
import sys
from collections import defaultdict
from datetime import datetime, timedelta

LIVE = {"active", "checked_in"}


def load(path):
    rows = [r for r in json.load(open(path, encoding="utf-8")) if r["status"] in LIVE]
    for r in rows:
        r["s"] = datetime.fromisoformat(r["start"])
        r["e"] = r["s"] + timedelta(hours=r["hours"])
    return rows


def overlaps(group):
    group = sorted(group, key=lambda r: r["s"])
    return [(a["id"], b["id"]) for a, b in zip(group, group[1:]) if b["s"] < a["e"]]


def main(path):
    rows = load(path)
    by_room, by_student, per_day = defaultdict(list), defaultdict(list), defaultdict(int)
    for r in rows:
        by_room[r["room"]].append(r)
        by_student[r["student"]].append(r)
        per_day[(r["student"], r["s"].date())] += r["hours"]
    problems = []
    for room, g in by_room.items():
        problems += [f"αίθουσα {room}: {a} και {b} επικαλύπτονται" for a, b in overlaps(g)]
    for sid, g in by_student.items():
        problems += [f"φοιτητής {sid}: {a} και {b} επικαλύπτονται" for a, b in overlaps(g)]
    problems += [f"φοιτητής {sid}: {h} ώρες στις {d}" for (sid, d), h in per_day.items() if h > 2]
    print(f"{len(rows)} ενεργές κρατήσεις, {len(problems)} παραβιάσεις")
    for p in problems:
        print(" ", p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "results/bookings.json"))
