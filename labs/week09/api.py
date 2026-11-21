"""Λεπτό HTTP API πάνω από το CheckoutService (Εβδομάδα 9).

Το API μόνο μεταφράζει: HTTP σε κλήσεις του CheckoutService και του Order,
εξαιρέσεις σε κωδικούς κατάστασης. Οι εξαρτήσεις (πύλη, εστιατόριο, ρολόι)
δηλώνονται με Depends, ώστε στα tests να αντικαθίστανται.

Αντιγράφεται στο foodorder/src/foodorder/api.py (το αντίγραφο αγνοείται από
το .gitignore, ώστε οι μετρήσεις κάλυψης των Εβδομάδων 6–8 να μένουν ίδιες).
"""

from datetime import datetime
from decimal import Decimal

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel

from foodorder import Cart
from foodorder.checkout import (CheckoutService, EmptyCartError,
                                PaymentDeclinedError, RestaurantClosedError)
from foodorder.orders import InvalidTransitionError
from foodorder.payments import SandboxGateway
from foodorder.restaurant import Restaurant

app = FastAPI()
CARTS: dict[str, Cart] = {}
ORDERS: dict = {}
_gateway = SandboxGateway()
_restaurant = Restaurant("Πιτσαρία")


def get_gateway():
    return _gateway


def get_restaurant():
    return _restaurant


def get_clock():
    return datetime.now


class ItemIn(BaseModel):
    name: str
    unit_price: Decimal
    qty: int = 1


class CheckoutIn(BaseModel):
    card_token: str
    coupon: Decimal = Decimal("0")


@app.post("/carts/{cid}/items", status_code=201)
def add_item(cid: str, item: ItemIn):
    cart = CARTS.setdefault(cid, Cart())
    cart.add(item.name, item.unit_price, item.qty)
    return {"subtotal": str(cart.subtotal())}


@app.post("/carts/{cid}/checkout", status_code=201)
def checkout(cid: str, body: CheckoutIn,
             gateway=Depends(get_gateway), restaurant=Depends(get_restaurant),
             clock=Depends(get_clock)):
    cart = CARTS.setdefault(cid, Cart())
    try:
        order = CheckoutService(gateway, restaurant).place_order(
            cart, body.card_token, body.coupon, now=clock())
    except EmptyCartError:
        raise HTTPException(400, "empty_cart")
    except RestaurantClosedError:
        raise HTTPException(409, "restaurant_closed")
    except PaymentDeclinedError as e:
        raise HTTPException(402, e.reason)
    ORDERS[order.id] = order
    return {"id": order.id, "total": str(order.total), "status": order.status.name}


@app.post("/orders/{oid}/cancel")
def cancel(oid: str, gateway=Depends(get_gateway)):
    order = ORDERS.get(oid)
    if order is None:
        raise HTTPException(404, "not_found")
    try:
        refunded = order.cancel_by_customer(gateway)
    except InvalidTransitionError:
        raise HTTPException(409, "cannot_cancel")
    return {"status": order.status.name, "refunded": refunded}


@app.get("/orders/{oid}")
def get_order(oid: str):
    order = ORDERS.get(oid)
    if order is None:
        raise HTTPException(404, "not_found")
    return {"id": order.id, "total": str(order.total), "status": order.status.name}
