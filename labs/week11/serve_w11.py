"""Εξυπηρετητής του foodorder για το load test της Εβδομάδας 11.

    python labs/week11/serve_w11.py                 # http://127.0.0.1:8011
    FOODORDER_PAY_MS=80 FOODORDER_PAY_POOL=2 python labs/week11/serve_w11.py

Χρησιμοποιεί το API της Εβδομάδας 9 (labs/week09/api.py, αντιγραμμένο στο
foodorder/src/foodorder/api.py) με τρεις αντικαταστάσεις, όπως στα tests:

- ρολόι σταθερό στις 13:00 μιας Δευτέρας, ώστε το happy hour να μην αλλάζει τα ποσά·
- εστιατόριο πάντα ανοικτό (το D5 εξαρτάται από την ώρα του μηχανήματος)·
- πύλη πληρωμών με καθυστέρηση και περιορισμένες ταυτόχρονες συνδέσεις, όπως η
  sandbox του παρόχου: FOODORDER_PAY_MS χιλιοστά ανά κλήση (προεπιλογή 80) και
  FOODORDER_PAY_POOL συνδέσεις (προεπιλογή 2).
"""

from __future__ import annotations

import os
import random
import threading
import time
from datetime import datetime

import uvicorn

from foodorder import api
from foodorder.payments import SandboxGateway

PAY_MS = int(os.environ.get("FOODORDER_PAY_MS", "80"))
PAY_POOL = int(os.environ.get("FOODORDER_PAY_POOL", "2"))


class PooledGateway(SandboxGateway):
    """Η sandbox με χρόνο απόκρισης και όριο ταυτόχρονων συνδέσεων."""

    def __init__(self, ms: int, pool: int) -> None:
        super().__init__()
        self._ms = ms
        self._pool = threading.BoundedSemaphore(pool)
        self._lock = threading.Lock()

    def _call(self) -> None:
        with self._pool:
            time.sleep(self._ms / 1000 * random.uniform(0.8, 1.2))

    def authorize(self, amount, card_token):
        self._call()
        with self._lock:
            return super().authorize(amount, card_token)

    def refund(self, ref, amount):
        self._call()
        with self._lock:
            return super().refund(ref, amount)


class AlwaysOpen:
    name = "Πιτσαρία"

    def is_open(self) -> bool:
        return True


LUNCH = datetime(2026, 12, 7, 13, 0)
gateway = PooledGateway(PAY_MS, PAY_POOL)
restaurant = AlwaysOpen()

api.app.dependency_overrides[api.get_gateway] = lambda: gateway
api.app.dependency_overrides[api.get_restaurant] = lambda: restaurant
api.app.dependency_overrides[api.get_clock] = lambda: (lambda: LUNCH)

if __name__ == "__main__":
    print(f"πύλη: {PAY_MS} ms ανά κλήση, {PAY_POOL} ταυτόχρονες συνδέσεις")
    uvicorn.run(api.app, host="127.0.0.1", port=8011, log_level="warning")
