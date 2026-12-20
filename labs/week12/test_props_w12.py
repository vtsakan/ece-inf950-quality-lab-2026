"""Εβδομάδα 12, Μέρος Γ: ιδιότητες με Hypothesis για το καλάθι και το σύνολο του foodorder.

Τρέχει από τη ρίζα του αποθετηρίου του μαθήματος:

    python -m pytest labs/week12/test_props_w12.py -p no:randomly --hypothesis-show-statistics

Οι τιμές είναι σε ευρώ με δύο δεκαδικά, όπως στο σύστημα. Η ώρα είναι 12:00, εκτός happy hour.
"""

from datetime import datetime
from decimal import Decimal

from hypothesis import example, given, settings  # noqa: F401  το example χρησιμοποιείται στο βήμα 2
from hypothesis import strategies as st

from foodorder import Cart
from foodorder.pricing import total

NOON = datetime(2026, 10, 5, 12, 0)

prices = st.decimals(min_value="0.50", max_value="30.00", places=2)
names = st.sampled_from(["πίτσα", "σουβλάκι", "σαλάτα", "νερό", "γλυκό"])
lines = st.lists(st.tuples(names, prices, st.integers(min_value=1, max_value=5)), min_size=1, max_size=8)


# ---------------------------------------------------------------- Ιδιότητα 1
# Μοντέλο: ένα λεξικό όνομα → (τιμή, ποσότητα). Όταν το ίδιο προϊόν προστίθεται
# ξανά, αυξάνεται η ποσότητα και κρατιέται η πρώτη τιμή (FR-01).
@given(lines)
def test_subtotal_matches_model(items):
    cart = Cart()
    model: dict[str, tuple[Decimal, int]] = {}
    for name, price, qty in items:
        cart.add(name, price, qty)
        p, q = model.get(name, (price, 0))
        model[name] = (p, q + qty)
    assert cart.subtotal() == sum(p * q for p, q in model.values())


# ---------------------------------------------------------------- Ιδιότητα 2
# FR-03: δωρεάν αποστολή όταν το ποσό είναι τουλάχιστον 15,00 €, αλλιώς 2,00 €.
# Βήμα 1: τρέξτε το test όπως είναι. Βήμα 2: βγάλτε το σχόλιο από το @example.
@given(st.lists(prices, min_size=1, max_size=5))
# @example([Decimal("15.00")])
def test_delivery_fee_rule(ps):
    cart = Cart()
    for i, p in enumerate(ps):
        cart.add(f"p{i}", p)
    expected_fee = Decimal("2.00") if cart.subtotal() < Decimal("15.00") else Decimal("0.00")
    assert total(cart, now=NOON) == cart.subtotal() + expected_fee


# ---------------------------------------------------------------- Ιδιότητα 3
# «Ένα ακόμη προϊόν δεν κάνει ποτέ την παραγγελία φθηνότερη.» Ισχύει;
@settings(max_examples=1000)
@given(st.lists(prices, min_size=1, max_size=5), prices)
def test_one_more_item_never_cheaper(ps, extra):
    cart = Cart()
    for i, p in enumerate(ps):
        cart.add(f"p{i}", p)
    before = total(cart, now=NOON)
    cart.add("extra", extra)
    assert total(cart, now=NOON) >= before
