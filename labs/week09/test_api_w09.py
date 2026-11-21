"""Εβδομάδα 9 · Λυμένο: integration και API tests για το foodorder.

Προϋπόθεση: cp labs/week09/api.py foodorder/src/foodorder/api.py
Αντιγράφεται στο foodorder/tests/ (το αντίγραφο αγνοείται από το .gitignore).
Ο οδηγός είναι ο TestClient: πραγματικά HTTP αιτήματα χωρίς server.
Πραγματικά: API, Cart, pricing, CheckoutService, Order. Doubles: πύλη, εστιατόριο, ρολόι.
"""

from datetime import datetime
from unittest.mock import create_autospec

import pytest
from fastapi.testclient import TestClient

from foodorder import api
from foodorder.payments import SandboxGateway

NOON = datetime(2026, 11, 16, 12, 0)        # Δευτέρα, εκτός happy hour


class StubRestaurant:
    name = "Δοκιμή"

    def __init__(self, open_=True):
        self._open = open_

    def is_open(self, now=None):
        return self._open


class RefundFailsGateway(SandboxGateway):
    def refund(self, ref, amount):
        return False


@pytest.fixture
def gateway():
    return SandboxGateway()


@pytest.fixture
def client(gateway):
    api.CARTS.clear()
    api.ORDERS.clear()
    api.app.dependency_overrides[api.get_restaurant] = StubRestaurant
    api.app.dependency_overrides[api.get_gateway] = lambda: gateway
    api.app.dependency_overrides[api.get_clock] = lambda: (lambda: NOON)
    yield TestClient(api.app)
    api.app.dependency_overrides.clear()


def place(client, cid="c1", token="tok"):
    client.post(f"/carts/{cid}/items", json={"name": "Πίτσα", "unit_price": "12.00"})
    return client.post(f"/carts/{cid}/checkout", json={"card_token": token})


# ---------------------------------------------------------------------------
# TC-IT-01..05 · Ολοκλήρωση παραγγελίας (FR-02, FR-07, FR-10)
# ---------------------------------------------------------------------------
@pytest.mark.req("FR-02")
def test_TC_IT_01_checkout_201_with_final_amount(client, gateway):
    r = place(client)
    assert r.status_code == 201
    body = r.json()
    assert (body["status"], body["total"]) == ("SUBMITTED", "14.00")     # 12,00 + 2,00 αποστολή
    assert list(gateway.charges.values()) == [api.ORDERS[body["id"]].total]


@pytest.mark.req("FR-10")
def test_TC_IT_02_declined_card_402_cart_kept(client, gateway):
    r = place(client, token="declined-1")
    assert r.status_code == 402
    assert r.json() == {"detail": "card_declined"}
    assert gateway.charges == {}
    again = client.post("/carts/c1/checkout", json={"card_token": "tok"})
    assert again.status_code == 201


@pytest.mark.req("FR-02")
def test_TC_IT_03_empty_cart_400(client, gateway):
    assert client.post("/carts/zz/checkout", json={"card_token": "tok"}).status_code == 400
    assert gateway.charges == {}


@pytest.mark.req("FR-07")
def test_TC_IT_04_closed_restaurant_409_no_charge(client):
    gw = create_autospec(SandboxGateway, instance=True)
    api.app.dependency_overrides[api.get_gateway] = lambda: gw
    api.app.dependency_overrides[api.get_restaurant] = lambda: StubRestaurant(open_=False)
    r = place(client)
    assert r.status_code == 409
    gw.authorize.assert_not_called()


@pytest.mark.req("FR-05")
@pytest.mark.parametrize("item", [
    pytest.param({"name": "Πίτσα", "unit_price": "abc"}, id="τιμή-όχι-αριθμός"),
    pytest.param({"unit_price": "12.00"}, id="λείπει-όνομα"),
    pytest.param({"name": "Πίτσα", "unit_price": "12.00", "qty": "δύο"}, id="ποσότητα-όχι-ακέραιος"),
])
def test_TC_IT_05_malformed_item_422(client, item):
    assert client.post("/carts/c1/items", json=item).status_code == 422
    assert "c1" not in api.CARTS or api.CARTS["c1"].is_empty()


# ---------------------------------------------------------------------------
# TC-IT-06..10 · Ακύρωση (FR-11, FR-12)
# ---------------------------------------------------------------------------
MOVES = {
    "SUBMITTED": [],
    "ACCEPTED": ["accept"],
    "PREPARING": ["accept", "start_preparing"],
    "DISPATCHED": ["accept", "start_preparing", "dispatch"],
    "DELIVERED": ["accept", "start_preparing", "dispatch", "deliver"],
}


@pytest.mark.req("FR-11")
@pytest.mark.parametrize("state, code", [
    pytest.param("SUBMITTED", 200, id="TC-IT-06-SUBMITTED"),
    pytest.param("ACCEPTED", 409, id="TC-IT-07-ACCEPTED", marks=pytest.mark.xfail(strict=True, reason="D3")),
    pytest.param("PREPARING", 409, id="TC-IT-08-PREPARING"),
    pytest.param("DISPATCHED", 409, id="TC-IT-08-DISPATCHED"),
    pytest.param("DELIVERED", 409, id="TC-IT-08-DELIVERED"),
])
def test_cancel_by_state(client, gateway, state, code):
    oid = place(client).json()["id"]
    for step in MOVES[state]:
        getattr(api.ORDERS[oid], step)()     # γκρίζο κουτί: το API δεν εκθέτει ακόμη τις ενέργειες του εστιατορίου
    r = client.post(f"/orders/{oid}/cancel")
    assert r.status_code == code
    if code == 200:
        assert r.json() == {"status": "CANCELLED", "refunded": True}
        assert list(gateway.refunds.values()) == [api.ORDERS[oid].total]
    else:
        assert api.ORDERS[oid].status.name == state
        assert gateway.refunds == {}


@pytest.mark.req("FR-11")
def test_TC_IT_09_second_cancel_409(client):
    oid = place(client).json()["id"]
    client.post(f"/orders/{oid}/cancel")
    assert client.post(f"/orders/{oid}/cancel").status_code == 409


def test_TC_IT_10_unknown_order_404(client):
    assert client.get("/orders/ORD-99999").status_code == 404
    assert client.post("/orders/ORD-99999/cancel").status_code == 404


@pytest.mark.req("FR-12")
@pytest.mark.xfail(strict=True, reason="D4: η FR-12 δεν υλοποιείται")
def test_TC_IT_11_failed_refund_is_queued(client):
    gw = RefundFailsGateway()
    api.app.dependency_overrides[api.get_gateway] = lambda: gw
    oid = place(client).json()["id"]
    body = client.post(f"/orders/{oid}/cancel").json()
    assert body["status"] == "CANCELLED"
    assert body["refunded"] is False
    assert body.get("refund") == "pending_retry"


# ---------------------------------------------------------------------------
# TC-IT-12 · Η πύλη δεν απαντά
# ---------------------------------------------------------------------------
def test_TC_IT_12_gateway_down_no_order_cart_kept(client):
    """Καμία απαίτηση δεν ορίζει τον κωδικό. Ελέγχουμε ό,τι δεν πρέπει να συμβεί."""
    gw = create_autospec(SandboxGateway, instance=True)
    gw.authorize.side_effect = ConnectionError("πύλη μη διαθέσιμη")
    api.app.dependency_overrides[api.get_gateway] = lambda: gw
    raw = TestClient(api.app, raise_server_exceptions=False)
    r = place(raw)
    assert r.status_code == 500          # το σημερινό αποτέλεσμα, καταγράφεται ως κίνδυνος
    assert api.ORDERS == {}
    assert not api.CARTS["c1"].is_empty()


# ---------------------------------------------------------------------------
# TC-IT-13 · Από άκρη σε άκρη
# ---------------------------------------------------------------------------
@pytest.mark.req("FR-02", "FR-03", "FR-11")
def test_TC_IT_13_order_lifecycle_through_api(client):
    r = client.post("/carts/c9/items", json={"name": "Σαλάτα", "unit_price": "6.50", "qty": 2})
    assert r.json() == {"subtotal": "13.00"}
    order = client.post("/carts/c9/checkout", json={"card_token": "tok"}).json()
    assert order["total"] == "15.00"                                     # 13,00 + 2,00 αποστολή
    oid = order["id"]
    assert client.get(f"/orders/{oid}").json()["status"] == "SUBMITTED"
    assert client.post(f"/orders/{oid}/cancel").json() == {"status": "CANCELLED", "refunded": True}
    assert client.post("/carts/c9/checkout", json={"card_token": "tok"}).status_code == 400
