"""Εβδομάδα 10 · Μέρος Α: η αναφορά INC-D4 ως tests.

Αντιγράφεται στο foodorder/tests/ (το αντίγραφο αγνοείται από το git).
Το πρώτο test καταγράφει τη σημερινή συμπεριφορά (το σύμπτωμα) και περνά.
Το δεύτερο γράφει την αναμενόμενη συμπεριφορά της FR-12 με τη διεπαφή που
προτείνει η αναφορά (`foodorder.refunds`) και μένει xfail μέχρι τη διόρθωση.
"""

from decimal import Decimal

import pytest

from foodorder import Order, Status


class RefundFailsGateway:
    """Η πύλη δέχεται τη χρέωση αλλά απορρίπτει κάθε επιστροφή."""

    def __init__(self):
        self.refund_calls = []

    def refund(self, ref, amount):
        self.refund_calls.append((ref, amount))
        return False


@pytest.fixture
def order():
    return Order(total=Decimal("18.00"), payment_ref="PAY-00031", lines=[("πίτσα", 2, Decimal("9.00"))])


@pytest.mark.req("FR-12")
def test_INC_D4_symptom_refund_lost_silently(order):
    """Σύμπτωμα: η ακύρωση ολοκληρώνεται, η επιστροφή απορρίπτεται, και δεν μένει κανένα ίχνος."""
    gw = RefundFailsGateway()
    refunded = order.cancel_by_customer(gw)
    assert order.status is Status.CANCELLED
    assert refunded is False
    assert gw.refund_calls == [("PAY-00031", Decimal("18.00"))]      # μία προσπάθεια, καμία επανάληψη


@pytest.mark.req("FR-12")
@pytest.mark.xfail(strict=True, raises=(ImportError, AssertionError), reason="INC-D4: η FR-12 δεν υλοποιείται")
def test_INC_D4_failed_refund_is_queued_and_support_informed(order):
    from foodorder import refunds          # προτεινόμενη διεπαφή της αναφοράς

    refunds.reset()
    order.cancel_by_customer(RefundFailsGateway())
    assert refunds.pending() == [("PAY-00031", Decimal("18.00"))]
    assert refunds.support_notices() == [("refund_failed", order.id)]
