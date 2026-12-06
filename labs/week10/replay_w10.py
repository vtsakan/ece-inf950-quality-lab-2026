"""Επανάληψη μιας συνεδρίας της εφαρμογής κινητού πάνω στο foodorder (Εβδομάδα 10, Μέρος Γ).

    python labs/week10/replay_w10.py labs/week10/orders_w10.json

Κάθε ενέργεια είναι λίστα: ["add", όνομα, τιμή, ποσότητα], ["set_qty", όνομα, ποσότητα],
["remove", όνομα], ["coupon", ποσό], ["total", "ΩΩ:ΛΛ"].
"""

from __future__ import annotations

import json
import sys
from datetime import datetime

from foodorder import Cart
from foodorder.pricing import total

DAY = datetime(2026, 11, 23)


def replay(actions: list) -> list:
    """Εκτελεί τις ενέργειες με τη σειρά. Επιστρέφει τα σύνολα που ζητήθηκαν."""
    cart, coupon, totals = Cart(), 0, []
    for act in actions:
        kind, *args = act
        if kind == "add":
            cart.add(*args)
        elif kind == "set_qty":
            cart.set_qty(*args)
        elif kind == "remove":
            cart.remove(*args)
        elif kind == "coupon":
            coupon = args[0]
        elif kind == "total":
            h, m = map(int, args[0].split(":"))
            totals.append(total(cart, coupon, now=DAY.replace(hour=h, minute=m)))
        else:
            raise ValueError(f"άγνωστη ενέργεια {kind}")
    return totals


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "labs/week10/orders_w10.json"
    with open(path, encoding="utf-8") as f:
        actions = json.load(f)
    print(f"{len(actions)} ενέργειες")
    print(replay(actions))
