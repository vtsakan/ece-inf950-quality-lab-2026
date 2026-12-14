"""Ελάχιστο παράδειγμα locustfile για το StudyRoom (Εβδομάδα 11).

ΔΕΝ είναι μοντέλο φορτίου: έχει μία ενέργεια και τυχαίες επιλογές. Το δικό σας
locustfile (Ε11.3) υλοποιεί το μοντέλο της Ε11.2: μείγμα ενεργειών, χρόνους
σκέψης, άφιξη χρηστών, και τι θεωρείται αποτυχία.

    locust -f studyroom/perf/locustfile_example.py --host http://127.0.0.1:8000 \
           --headless -u 100 -r 20 -t 60s --csv results/example
"""

import itertools
import random
from datetime import datetime, timedelta

from locust import HttpUser, between, task

ROOMS = ["Α-1", "Α-2", "Β-1", "Β-2", "Γ-1"]
MONDAY = datetime(2026, 12, 14)
_ids = itertools.count(2001)


class Student(HttpUser):
    wait_time = between(1, 3)

    def on_start(self):
        self.headers = {"Authorization": f"Bearer uid:{next(_ids)}"}

    @task
    def book(self):
        start = MONDAY + timedelta(days=random.randint(0, 4), hours=random.randint(9, 20))
        with self.client.post("/bookings", headers=self.headers, name="POST /bookings", catch_response=True,
                              json={"room": random.choice(ROOMS), "start": start.isoformat(), "hours": 1}) as r:
            if r.status_code == 409:
                r.success()       # απόρριψη από κανόνα: είναι αποτυχία για τη μέτρηση; (Ε11.2)
