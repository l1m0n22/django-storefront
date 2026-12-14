"""Оформление заказа: всё в одной транзакции, остатки блокируются на время списания."""
from django.db import transaction
from django.db.models import F

from .models import Order, OrderItem, Product


class OutOfStock(Exception):
    def __init__(self, product):
        self.product = product
        super().__init__(f"Недостаточно товара: {product.name}")


@transaction.atomic
def place_order(cart, form_data):
    lines = cart.lines()
    if not lines:
        raise ValueError("Корзина пуста")

    # select_for_update: два покупателя не купят последний товар одновременно
    ids = [line["product"].id for line in lines]
    locked = Product.objects.select_for_update().in_bulk(ids)
    for line in lines:
        product = locked[line["product"].id]
        if product.stock < line["qty"]:
            raise OutOfStock(product)

    totals = cart.totals(form_data["delivery"])
    order = Order.objects.create(
        store=cart.store,
        promo=totals["promo"].code if totals["promo"] else "",
        subtotal=totals["subtotal"],
        discount=totals["discount"],
        delivery_price=totals["delivery"],
        total=totals["total"],
        **form_data,
    )
    OrderItem.objects.bulk_create([
        OrderItem(order=order, product=line["product"], name=line["product"].name,
                  size=line["size"], price=line["product"].price, qty=line["qty"])
        for line in lines
    ])
    for line in lines:
        Product.objects.filter(id=line["product"].id).update(
            stock=F("stock") - line["qty"], sold=F("sold") + line["qty"])

    cart.clear()
    return order
