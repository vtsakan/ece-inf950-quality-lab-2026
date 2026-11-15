"""Εβδομάδα 8 · Λυμένο: unit tests για το foodorder με ελεγχόμενο ρολόι και test doubles.

Προϋπόθεση: έχει εφαρμοστεί το labs/week08/foodorder-clock.patch
(Restaurant με παράμετρο clock, is_open(now), place_order που περνά το now).
Αντιγράφεται στο foodorder/tests/ (το αντίγραφο αγνοείται από το .gitignore).
"""

import re
from datetime import datetime, time, timedelta
from decimal import Decimal
from unittest.mock import Mock, create_autospec

import pytest

from foodorder import Cart
from foodorder.checkout import CheckoutService, PaymentDeclinedError, RestaurantClosedError
from foodorder.orders import Order, Status
from foodorder.payments import PaymentResult, SandboxGateway
from foodorder.restaurant import Restaurant

NOON = datetime(2026, 11, 9, 12, 0)          # Δευτέρα, εκτός happy hour (FR-08)


class FixedClock:
    """Fake ρολόι: επιστρέφει πάντα την ίδια στιγμή, μέχρι να προχωρήσει ρητά."""

    def __init__(self, at):
        self.at = at

    def __call__(self):
        return self.at

    def advance(self, **kw):
        self.at += timedelta(**kw)


class StubRestaurant:
    """Στέλεχος με τη διεπαφή του Restaurant μετά την αναδιάρθρωση."""

    name = "Δοκιμή"

    def __init__(self, open_=True):
        self._open = open_

    def is_open(self, now=None):
        return self._open


@pytest.fixture
def pizza_cart():
    cart = Cart()
    cart.add("Πίτσα", Decimal("12.00"))
    return cart


@pytest.fixture
def gateway():
    """Mock με spec: άγνωστη μέθοδος ή λάθος ορίσματα δίνουν σφάλμα."""
    return create_autospec(SandboxGateway, instance=True)


# ---------------------------------------------------------------------------
# Βήμα 3 · Ωράριο με ελεγχόμενο ρολόι (FR-07, NFR-04)
# ---------------------------------------------------------------------------
@pytest.mark.req("FR-07")
@pytest.mark.parametrize("hh, mm, ss, expected", [
    pytest.param(10, 59, 59, False, id="TC-UT-01-πριν-το-άνοιγμα"),
    pytest.param(11, 0, 0, True, id="TC-UT-02-άνοιγμα"),
    pytest.param(23, 29, 59, True, id="TC-UT-03-πριν-το-κλείσιμο"),
    pytest.param(23, 30, 0, False, id="TC-UT-04-κλείσιμο"),
])
def test_opening_hours(hh, mm, ss, expected):
    clock = FixedClock(datetime(2026, 11, 9, hh, mm, ss))
    assert Restaurant("Τ", clock=clock).is_open() is expected


@pytest.mark.req("FR-07")
def test_TC_UT_05_closes_while_customer_waits():
    clock = FixedClock(datetime(2026, 11, 9, 23, 25))
    restaurant = Restaurant("Τ", clock=clock)
    assert restaurant.is_open()
    clock.advance(minutes=5)
    assert not restaurant.is_open()


@pytest.mark.req("FR-07", "NFR-04")
def test_TC_UT_06_place_order_uses_given_time_for_opening_hours(pizza_cart, gateway):
    """Πραγματικό Restaurant και ρητή ώρα 23:45: κλειστό, όποια ώρα κι αν τρέχει το test."""
    service = CheckoutService(gateway, Restaurant("Τ"))
    with pytest.raises(RestaurantClosedError):
        service.place_order(pizza_cart, "tok", now=datetime(2026, 11, 9, 23, 45))
    gateway.authorize.assert_not_called()


@pytest.mark.req("NFR-04")
def test_TC_UT_07_default_clock_is_system_clock():
    """Χωρίς clock, το Restaurant συμπεριφέρεται όπως πριν την αναδιάρθρωση."""
    restaurant = Restaurant("Τ", opens=time(0, 0), closes=time(23, 59, 59, 999999))
    assert restaurant.is_open() is True


# ---------------------------------------------------------------------------
# Βήμα 4 · CheckoutService με doubles (FR-02, FR-10, FR-11)
# ---------------------------------------------------------------------------
@pytest.mark.req("FR-07")
def test_TC_UT_08_closed_restaurant_never_charges(pizza_cart, gateway):
    service = CheckoutService(gateway, StubRestaurant(open_=False))
    with pytest.raises(RestaurantClosedError):
        service.place_order(pizza_cart, "tok", now=NOON)
    gateway.authorize.assert_not_called()


@pytest.mark.req("FR-10")
def test_TC_UT_09_declined_card_keeps_cart(pizza_cart, gateway):
    gateway.authorize.return_value = PaymentResult(ok=False, reason="card_declined")
    service = CheckoutService(gateway, StubRestaurant())
    with pytest.raises(PaymentDeclinedError) as exc:
        service.place_order(pizza_cart, "tok", now=NOON)
    assert exc.value.reason == "card_declined"
    assert not pizza_cart.is_empty()


@pytest.mark.req("FR-02")
def test_TC_UT_10_gateway_receives_final_amount(pizza_cart, gateway):
    gateway.authorize.return_value = PaymentResult(ok=True, ref="PAY-1")
    order = CheckoutService(gateway, StubRestaurant()).place_order(pizza_cart, "tok", now=NOON)
    gateway.authorize.assert_called_once_with(Decimal("14.00"), "tok")   # 12,00 + 2,00 αποστολή
    assert order.total == Decimal("14.00")
    assert pizza_cart.is_empty()


@pytest.mark.req("FR-11")
def test_TC_UT_11_cancel_refunds_same_payment_and_amount(pizza_cart):
    spy = Mock(wraps=SandboxGateway())
    order = CheckoutService(spy, StubRestaurant()).place_order(pizza_cart, "tok", now=NOON)
    assert order.cancel_by_customer(spy) is True
    spy.refund.assert_called_once_with(order.payment_ref, order.total)
    assert order.status is Status.CANCELLED


# ---------------------------------------------------------------------------
# Βήμα 5 · Αριθμός παραγγελίας ανεξάρτητος από τη σειρά εκτέλεσης (D7)
# ---------------------------------------------------------------------------
def test_TC_UT_12_order_id_format():
    order = Order(total=Decimal("10.00"), payment_ref="P1", lines=[])
    assert re.fullmatch(r"ORD-\d{5}", order.id)


def test_TC_UT_13_order_ids_are_unique():
    a = Order(total=Decimal("10.00"), payment_ref="P1", lines=[])
    b = Order(total=Decimal("10.00"), payment_ref="P2", lines=[])
    assert a.id != b.id


# ---------------------------------------------------------------------------
# Βήμα 6 · Σκόπιμο ελάττωμα
#
# Αλλαγή: στο Restaurant.is_open το `now.time() < self.closes` έγινε
# `now.time() <= self.closes`.
# Αποτέλεσμα: απέτυχαν τα TC-UT-04 και TC-UT-05, τα δύο tests που φτάνουν
# ακριβώς στις 23:30:00 (το εστιατόριο φαινόταν ανοιχτό). Τα υπόλοιπα πέρασαν.
# Επαναφορά: όλα πράσινα. Χωρίς την οριακή τιμή 23:30:00 η αλλαγή δεν θα
# εντοπιζόταν από κανένα test.
# ---------------------------------------------------------------------------
