"""Load test του foodorder (Εβδομάδα 11, Μέρος Β).

    locust -f labs/week11/locustfile_w11.py --host http://127.0.0.1:8011 \
           --headless -u 50 -r 10 -t 60s --csv results/w11_50

Κάθε εικονικός χρήστης είναι ένας πελάτης που, με διαλείμματα 1–3 s,
προσθέτει 1–3 προϊόντα, πληρώνει, και κοιτάζει την κατάσταση της παραγγελίας.
Ένας στους δέκα ακυρώνει. Μία στις είκοσι κάρτες απορρίπτεται (402).
"""

import itertools
import random

from locust import HttpUser, between, task

MENU = [("Μαργαρίτα", "8.50"), ("Σαλάτα", "6.20"), ("Νερό", "0.80"),
        ("Σουβλάκι", "3.20"), ("Πατάτες", "3.00"), ("Μπακλαβάς", "2.80")]
_ids = itertools.count(1)


class Customer(HttpUser):
    wait_time = between(1, 3)

    def on_start(self):
        self.cid = f"c{next(_ids)}"
        self.orders = []

    @task(4)
    def order(self):
        for name, price in random.sample(MENU, random.randint(1, 3)):
            self.client.post(f"/carts/{self.cid}/items",
                             json={"name": name, "unit_price": price, "qty": random.randint(1, 2)},
                             name="/carts/[cid]/items")
        token = "declined-test" if random.random() < 0.05 else "tok_visa"
        with self.client.post(f"/carts/{self.cid}/checkout", json={"card_token": token},
                              name="/carts/[cid]/checkout", catch_response=True) as r:
            if r.status_code == 402:
                r.success()                 # απόρριψη κάρτας: αναμενόμενη απάντηση, όχι αποτυχία
            elif r.status_code == 201:
                self.orders.append(r.json()["id"])
        if self.orders and random.random() < 0.1:
            self.client.post(f"/orders/{self.orders.pop()}/cancel", name="/orders/[id]/cancel")

    @task(1)
    def status(self):
        if self.orders:
            self.client.get(f"/orders/{random.choice(self.orders)}", name="/orders/[id]")
