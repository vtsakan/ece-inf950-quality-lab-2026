"""Εβδομάδα 9 · Λυμένο: contract tests για τη διεπαφή PaymentGateway.

Το ίδιο συμβόλαιο τρέχει απέναντι σε κάθε υλοποίηση: το SandboxGateway του
foodorder και το FakeGateway των tests. Όταν δοθεί πρόσβαση στο sandbox του
πραγματικού παρόχου, προστίθεται ο client του στο params, χωρίς αλλαγή στα tests.
"""

import itertools
from decimal import Decimal

import pytest

from foodorder.payments import PaymentResult, SandboxGateway


class FakeGateway:
    """Fake των tests, διορθωμένο ώστε να περνά το συμβόλαιο (βλ. SOLVED.md, Ενότητα 6)."""

    def __init__(self):
        self._n = itertools.count(1)
        self.charges = {}
        self.refunds = {}

    def authorize(self, amount, card_token):
        if card_token.startswith("declined"):
            return PaymentResult(ok=False, reason="card_declined")
        ref = f"F{next(self._n)}"
        self.charges[ref] = amount
        return PaymentResult(ok=True, ref=ref)

    def refund(self, ref, amount):
        if ref not in self.charges:
            return False
        self.refunds[ref] = amount
        return True


@pytest.fixture(params=[SandboxGateway, FakeGateway])
def gateway(request):
    return request.param()


def test_CT_01_authorize_returns_ref(gateway):
    r = gateway.authorize(Decimal("10.00"), "tok")
    assert r.ok and r.ref


def test_CT_02_refs_are_unique(gateway):
    a = gateway.authorize(Decimal("10.00"), "tok")
    b = gateway.authorize(Decimal("10.00"), "tok")
    assert a.ref != b.ref


def test_CT_03_declined_token_rejected_with_reason(gateway):
    r = gateway.authorize(Decimal("10.00"), "declined-x")
    assert not r.ok
    assert r.reason == "card_declined"
    assert r.ref is None


def test_CT_04_refund_of_unknown_ref_fails(gateway):
    assert gateway.refund("NOPE", Decimal("1.00")) is False


def test_CT_05_refund_after_charge_succeeds(gateway):
    r = gateway.authorize(Decimal("10.00"), "tok")
    assert gateway.refund(r.ref, Decimal("10.00")) is True


def test_CT_06_amount_is_decimal_euros(gateway):
    """Η υπόθεση της προθέρμανσης: το ποσό είναι Decimal σε ευρώ, όχι ακέραιος σε λεπτά."""
    r = gateway.authorize(Decimal("14.00"), "tok")
    assert gateway.charges[r.ref] == Decimal("14.00")
