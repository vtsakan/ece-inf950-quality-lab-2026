"""Περιβάλλον load test για το StudyRoom (Εβδομάδα 11).

Αντιγράψτε το στο studyroom/perf/ του αποθετηρίου σας και προσαρμόστε το
όπου η δική σας έκδοση διαφέρει. Από τη ρίζα του αποθετηρίου:

    python studyroom/perf/serve_load.py --users 700
    python studyroom/perf/serve_load.py --users 700 --start 2026-12-13T19:59:50 \
           --metrics results/metrics.csv --dump results/bookings.json

Τι κάνει:
- φορτώνει τα δεδομένα του seed.py και επιπλέον --users φοιτητές με ΑΜ 2001, 2002, …·
- ρολόι που ξεκινά από το --start και προχωρά κανονικά (clock.use, αίτημα ΑΑ1),
  ώστε το άνοιγμα της Κυριακής στις 20:00 να συμβαίνει κατά τη διάρκεια του test·
- ταυτοποίηση με tokens "uid:<ΑΜ>". ΜΟΝΟ για περιβάλλον ελέγχου (βλ. Ε11.7)·
- προαιρετικά, καθυστερήσεις όπως στην πιλοτική λειτουργία (assignment/week10/README.md):
  --auth-ms για την υπηρεσία ταυτοποίησης και --store-ms για την εγγραφή κράτησης στη βάση·
- έναν worker του uvicorn: το store είναι στη μνήμη και δεν μοιράζεται μεταξύ διεργασιών·
- κάθε 2 s γράφει CPU και μνήμη (RSS) της διεργασίας στο --metrics·
- στο τέλος (Ctrl+C) γράφει όλες τις κρατήσεις στο --dump, για το check_invariants.py.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import threading
import time
from datetime import datetime, timedelta

import random

import psutil
import uvicorn

from studyroom import auth, clock, seed, store
from studyroom.api import app
from studyroom.models import Student


def moving_clock(start: datetime):
    t0 = time.monotonic()
    return lambda: start + timedelta(seconds=time.monotonic() - t0)


def jitter(ms: int) -> None:
    if ms:
        time.sleep(ms / 1000 * random.uniform(0.8, 1.2))


class SlowUidAuthenticator(auth.UidAuthenticator):
    """Το "uid:<ΑΜ>" με τον χρόνο απόκρισης της υπηρεσίας του ιδρύματος."""

    def __init__(self, ms: int) -> None:
        self.ms = ms

    def student_id(self, token):
        jitter(self.ms)
        return super().student_id(token)


def slow_store_writes(ms: int) -> None:
    original = store.add_booking

    def add_booking(booking):
        jitter(ms)                    # η εγγραφή στη βάση της πιλοτικής λειτουργίας
        return original(booking)

    store.add_booking = add_booking


def sample(path: str, stop: threading.Event) -> None:
    proc = psutil.Process(os.getpid())
    proc.cpu_percent(None)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["t", "now", "cpu_percent", "rss_mb", "bookings"])
        t0 = time.monotonic()
        while not stop.wait(2):
            w.writerow([round(time.monotonic() - t0, 1), clock.now().isoformat(timespec="seconds"),
                        proc.cpu_percent(None), round(proc.memory_info().rss / 2**20, 1),
                        len(store.all_bookings())])
            f.flush()


def dump(path: str) -> None:
    rows = [{"id": b.id, "student": b.student_id, "room": b.room_code, "start": b.start.isoformat(),
             "hours": b.hours, "members": list(b.members), "status": b.status,
             "created_at": b.created_at.isoformat() if b.created_at else None}
            for b in store.all_bookings()]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=1)
    print(f"{len(rows)} κρατήσεις στο {path}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--users", type=int, default=700)
    ap.add_argument("--start", default="2026-12-13T19:59:50")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--metrics", default="results/metrics.csv")
    ap.add_argument("--dump", default="results/bookings.json")
    ap.add_argument("--auth-ms", type=int, default=0, help="π.χ. 250, όπως η υπηρεσία του ιδρύματος")
    ap.add_argument("--store-ms", type=int, default=0, help="π.χ. 140, όπως η βάση της πιλοτικής")
    a = ap.parse_args()
    for p in (a.metrics, a.dump):
        os.makedirs(os.path.dirname(p) or ".", exist_ok=True)

    store.reset()
    seed.load()
    for i in range(a.users):
        sid = str(2001 + i)
        store.add_student(Student(sid, f"Φοιτητής {sid}", f"{sid}@uni.example.edu"))
    clock.use(moving_clock(datetime.fromisoformat(a.start)))
    auth.use(SlowUidAuthenticator(a.auth_ms))    # "uid:<ΑΜ>" χωρίς έλεγχο
    if a.store_ms:
        slow_store_writes(a.store_ms)

    stop = threading.Event()
    threading.Thread(target=sample, args=(a.metrics, stop), daemon=True).start()
    print(f"{a.users} φοιτητές · ρολόι από {a.start} · ταυτοποίηση {a.auth_ms} ms · "
          f"εγγραφή {a.store_ms} ms · http://127.0.0.1:{a.port}")
    try:
        uvicorn.run(app, host="127.0.0.1", port=a.port, workers=1, log_level="warning")
    finally:
        stop.set()
        dump(a.dump)


if __name__ == "__main__":
    main()
