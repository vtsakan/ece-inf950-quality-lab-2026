"""Micro-benchmark του CheckoutService (Εβδομάδα 11, Μέρος Α).

    python labs/week11/bench_w11.py

Μετρά, μέσα στη διεργασία, πόσο κρατά μία ολοκλήρωση παραγγελίας: καλάθι
3 προϊόντων, τιμολόγηση, χρέωση. Πρώτα με την πύλη sandbox χωρίς καθυστέρηση,
μετά με την πύλη του serve_w11.py. Όπως η Lec 6, χωρίς ταυτόχρονους χρήστες.
"""

import statistics
import time
from datetime import datetime

from foodorder import Cart
from foodorder.checkout import CheckoutService
from foodorder.payments import SandboxGateway

LUNCH = datetime(2026, 12, 7, 13, 0)


class AlwaysOpen:
    name = "Πιτσαρία"

    def is_open(self):
        return True


def run(gateway, n):
    svc = CheckoutService(gateway, AlwaysOpen())
    times = []
    for _ in range(n):
        cart = Cart()
        cart.add("Μαργαρίτα", "8.50")
        cart.add("Νερό", "0.80", 2)
        cart.add("Μπακλαβάς", "2.80")
        t0 = time.perf_counter()
        svc.place_order(cart, "tok_visa", now=LUNCH)
        times.append((time.perf_counter() - t0) * 1000)
    q = statistics.quantiles(times, n=100)
    return statistics.mean(times), q[49], q[94], q[98], max(times)


def show(label, r):
    print(f"{label:<32} μέσος {r[0]:8.3f} · p50 {r[1]:8.3f} · p95 {r[2]:8.3f} · p99 {r[3]:8.3f} · max {r[4]:8.3f} ms")


if __name__ == "__main__":
    show("sandbox, 10.000 φορές", run(SandboxGateway(), 10_000))
    import os, sys
    sys.path.insert(0, os.path.dirname(__file__))
    from serve_w11 import PooledGateway        # noqa: E402
    show("πύλη 80 ms, 200 φορές", run(PooledGateway(80, 2), 200))
