"""Εβδομάδα 12, Μέρος Β: δώδεκα μεταλλαγμένα του pricing.py απέναντι στα tests της ομάδας του ιστορικού.

Προετοιμασία, από τη ρίζα του αποθετηρίου του μαθήματος:

    git clone labs/week10/foodorder-history.bundle labs/week12/mut-lab
    git -C labs/week12/mut-lab checkout v1.0

Εκτέλεση:

    python labs/week12/mutate_w12.py labs/week12/mut-lab

Κάθε μεταλλαγμένο είναι μία μικρή αλλαγή σε μία γραμμή. Το script τη γράφει στο
pricing.py του κλώνου, τρέχει τα tests του κλώνου, και επαναφέρει το αρχείο.
Ένα μεταλλαγμένο σκοτώνεται όταν κάποιο test αποτύχει. Αλλιώς επιζεί.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

MUTANTS = [
    ("M01", "coupon < 0", "coupon <= 0"),
    ("M02", "max(subtotal - coupon,", "max(subtotal + coupon,"),
    ("M03", 'return max(subtotal - coupon, Decimal("0.00"))', 'return max(subtotal - coupon, Decimal("1.00"))'),
    ("M04", "17 <= now.hour", "17 < now.hour"),
    ("M05", "now.hour <= 19", "now.hour < 19"),
    ("M06", "amount * HAPPY_HOUR_RATE", "amount * (1 - HAPPY_HOUR_RATE)"),
    ("M07", "> FREE_DELIVERY_THRESHOLD", ">= FREE_DELIVERY_THRESHOLD"),
    ("M08", "    return DELIVERY_FEE", '    return Decimal("0.00")'),
    ("M09", "rounding=ROUND_HALF_UP", "rounding=ROUND_HALF_EVEN"),
    ("M10", "amount - happy_hour_discount", "amount + happy_hour_discount"),
    ("M11", "amount + delivery_fee(amount)", "amount - delivery_fee(amount)"),
    ("M12", "return amount.quantize(CENT, rounding=ROUND_HALF_UP)", "return amount"),
]


def run_tests(root: Path) -> bool:
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(root / "src")}
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", "-p", "no:randomly"],
                       cwd=root, capture_output=True, text=True, env=env)
    return r.returncode == 0


def main() -> int:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else "labs/week12/mut-lab").resolve()
    target = root / "src" / "foodorder" / "pricing.py"
    if not target.exists():
        print(f"Δεν βρέθηκε το {target}. Δείτε την προετοιμασία στην αρχή του αρχείου.")
        return 2
    original = target.read_text(encoding="utf-8")
    for d in root.rglob("__pycache__"):
        shutil.rmtree(d, ignore_errors=True)
    if not run_tests(root):
        print("Τα tests του κλώνου δεν περνούν χωρίς μετάλλαξη· είστε στο tag v1.0;")
        return 2
    killed = 0
    try:
        for mid, before, after in MUTANTS:
            if original.count(before) != 1:
                print(f"{mid}: δεν βρέθηκε μία φορά το «{before}»· ο κλώνος δεν είναι στο v1.0;")
                return 2
            target.write_text(original.replace(before, after), encoding="utf-8")
            for d in root.rglob("__pycache__"):          # αλλιώς η Python μπορεί να φορτώσει το παλιό .pyc
                shutil.rmtree(d, ignore_errors=True)
            dead = not run_tests(root)
            killed += dead
            print(f"{mid}  {'σκοτώθηκε' if dead else 'ΕΠΙΖΕΙ   '}  {before}  →  {after}")
    finally:
        target.write_text(original, encoding="utf-8")
    print(f"\nMutation score: {killed}/{len(MUTANTS)} = {killed / len(MUTANTS):.0%}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
