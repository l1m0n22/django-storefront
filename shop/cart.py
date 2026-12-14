"""Корзина и избранное в сессии. У каждого магазина своя корзина.

В сессии храним только id, размер и количество. Цены всегда берём из БД,
чтобы покупатель не мог подменить цену.
"""
from django.conf import settings

from .models import Product, PromoCode


class Cart:
    def __init__(self, request, store):
        self.session = request.session
        self.store = store
        self.key = f"cart_{store.slug}"
        self.promo_key = f"promo_{store.slug}"
        self.data = self.session.setdefault(self.key, {})

    # --- изменение ---
    @staticmethod
    def line_key(product_id, size=""):
        return f"{product_id}:{size}"

    def add(self, product, qty=1, size=""):
        key = self.line_key(product.id, size)
        current = self.data.get(key, 0)
        self.data[key] = min(current + qty, product.stock)
        self._save()

    def set(self, key, qty):
        if key not in self.data:
            return
        if qty <= 0:
            self.remove(key)
            return
        product_id = int(key.split(":")[0])
        stock = Product.objects.filter(id=product_id).values_list("stock", flat=True).first() or 0
        self.data[key] = min(qty, stock)
        self._save()

    def remove(self, key):
        self.data.pop(key, None)
        self._save()

    def clear(self):
        self.session.pop(self.key, None)
        self.session.pop(self.promo_key, None)
        self.session.modified = True

    def _save(self):
        self.session[self.key] = self.data
        self.session.modified = True

    # --- промокод ---
    def apply_promo(self, code):
        promo = PromoCode.objects.filter(code__iexact=code.strip(), is_active=True).first()
        if promo and (promo.store_id is None or promo.store_id == self.store.id):
            self.session[self.promo_key] = promo.code
            return promo
        self.session.pop(self.promo_key, None)
        return None

    @property
    def promo(self):
        code = self.session.get(self.promo_key)
        return PromoCode.objects.filter(code=code, is_active=True).first() if code else None

    # --- чтение ---
    def lines(self):
        ids = {int(k.split(":")[0]) for k in self.data}
        products = Product.objects.available().filter(store=self.store, id__in=ids).in_bulk()
        result = []
        for key, qty in self.data.items():
            pid, size = key.split(":", 1)
            product = products.get(int(pid))
            if product:  # товар могли снять с продажи
                result.append({"key": key, "product": product, "size": size,
                               "qty": qty, "total": product.price * qty})
        return result

    def __len__(self):
        return sum(self.data.values())

    def totals(self, delivery="courier"):
        subtotal = sum(line["total"] for line in self.lines())
        promo = self.promo
        discount = subtotal * promo.percent // 100 if promo else 0
        delivery_price = 0
        if delivery == "courier" and subtotal and subtotal - discount < settings.DELIVERY_FREE_FROM:
            delivery_price = settings.DELIVERY_COURIER_PRICE
        return {
            "subtotal": subtotal,
            "discount": discount,
            "delivery": delivery_price,
            "total": subtotal - discount + delivery_price,
            "promo": promo,
            "free_left": max(0, settings.DELIVERY_FREE_FROM - (subtotal - discount)),
        }


class Favorites:
    def __init__(self, request, store):
        self.session = request.session
        self.key = f"fav_{store.slug}"
        self.ids = self.session.setdefault(self.key, [])

    def toggle(self, product_id):
        if product_id in self.ids:
            self.ids.remove(product_id)
            added = False
        else:
            self.ids.append(product_id)
            added = True
        self.session[self.key] = self.ids
        self.session.modified = True
        return added

    def __contains__(self, product_id):
        return product_id in self.ids

    def __len__(self):
        return len(self.ids)
