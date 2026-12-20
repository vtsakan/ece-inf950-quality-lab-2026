"""Κατώφλι κυκλωματικής πολυπλοκότητας με ρητές, καταγεγραμμένες εξαιρέσεις (ratchet).

Χρήση (από τον φάκελο studyroom/):

    python cc_gate.py src --max 10
    python cc_gate.py src --max 10 --allow admin.py:handle=61 booking.py:validate_booking=38

Αποτυγχάνει (κωδικός εξόδου 1) όταν:
- μια συνάρτηση ή μέθοδος ξεπερνά το --max και δεν είναι στις εξαιρέσεις·
- μια εξαίρεση ξεπερνά την τιμή που καταγράφηκε (η πολυπλοκότητα μεγάλωσε).

Όταν μια εξαίρεση **μειωθεί**, το εργαλείο προτείνει τη νέα τιμή. Ενημερώστε την
στη ροή, ώστε το όριο να μην ξαναγυρίσει πίσω.

Χρειάζεται το radon (υπάρχει ήδη στα [dev] του studyroom).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from radon.complexity import cc_visit


def blocks(root: Path):
    files = [root] if root.is_file() else sorted(root.rglob("*.py"))
    for f in files:
        for b in cc_visit(f.read_text(encoding="utf-8")):
            name = f"{b.classname}.{b.name}" if getattr(b, "classname", None) else b.name
            yield f.name, name, b.lineno, b.complexity
            for m in getattr(b, "methods", []) or []:
                yield f.name, f"{b.name}.{m.name}", m.lineno, m.complexity


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Κατώφλι κυκλωματικής πολυπλοκότητας με εξαιρέσεις")
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--max", type=int, default=10)
    ap.add_argument("--allow", nargs="*", default=[], help="αρχείο.py:συνάρτηση=μέγιστη_τιμή")
    args = ap.parse_args(argv)
    allow = {}
    for a in args.allow:
        k, _, v = a.rpartition("=")
        allow[k] = int(v)

    failed = False
    seen = set()
    for p in args.paths:
        for fname, name, line, cc in blocks(Path(p)):
            key = f"{fname}:{name}"
            if key in allow:
                seen.add(key)
                if cc > allow[key]:
                    print(f"ΑΠΟΤΥΧΙΑ  {key} (γρ. {line}): CC {cc} > καταγεγραμμένη εξαίρεση {allow[key]}")
                    failed = True
                elif cc < allow[key]:
                    print(f"ΒΕΛΤΙΩΣΗ  {key}: CC {cc} < {allow[key]}· ενημερώστε την εξαίρεση σε {key}={cc}")
            elif cc > args.max:
                print(f"ΑΠΟΤΥΧΙΑ  {key} (γρ. {line}): CC {cc} > {args.max}")
                failed = True
    for key in sorted(set(allow) - seen):
        print(f"ΣΗΜΕΙΩΣΗ  η εξαίρεση {key} δεν αντιστοιχεί πια σε συνάρτηση· αφαιρέστε τη")
    print("Κυκλωματική πολυπλοκότητα: " + ("ΑΠΟΤΥΧΙΑ" if failed else f"OK (όριο {args.max}, εξαιρέσεις {len(allow)})"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
