from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .models import Order, Product


class ShopFlowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", stdout=StringIO())

    def product(self, store="volt", sized=False):
        qs = Product.objects.filter(store__slug=store, stock__gte=5)
        return qs.exclude(sizes="").first() if sized else qs.filter(sizes="").first()

    def add(self, p, **data):
        return self.client.post(reverse("shop:cart_add", args=[p.store.slug, p.id]), data)

    def test_pages_open(self):
        p = self.product()
        for url in [reverse("shop:index"), reverse("shop:store_home", args=["volt"]),
                    reverse("shop:catalog", args=["volt"]) + "?q=pulse&sort=cheap",
                    p.get_absolute_url(), reverse("shop:cart", args=["volt"])]:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_catalog_filter_by_price(self):
        r = self.client.get(reverse("shop:catalog", args=["volt"]), {"max": 10000})
        self.assertTrue(all(p.price <= 10000 for p in r.context["page"]))

    def test_size_required(self):
        p = self.product("maison", sized=True)
        self.add(p)
        self.assertEqual(len(self.client.session.get("cart_maison", {})), 0)
        self.add(p, size=p.size_list[0])
        self.assertEqual(len(self.client.session["cart_maison"]), 1)

    def test_cart_cannot_exceed_stock(self):
        p = self.product()
        self.add(p, qty=p.stock + 100)
        self.assertEqual(sum(self.client.session["cart_volt"].values()), p.stock)

    def test_promo_is_store_specific(self):
        self.add(self.product("haus"))
        self.client.post(reverse("shop:cart_promo", args=["haus"]), {"code": "VOLT15"})
        self.assertIsNone(self.client.session.get("promo_haus"))
        self.client.post(reverse("shop:cart_promo", args=["haus"]), {"code": "welcome10"})
        self.assertEqual(self.client.session["promo_haus"], "WELCOME10")

    def test_checkout_creates_order_and_decrements_stock(self):
        p = self.product()
        stock = p.stock
        self.add(p, qty=2)
        self.client.post(reverse("shop:cart_promo", args=["volt"]), {"code": "VOLT15"})
        r = self.client.post(reverse("shop:checkout", args=["volt"]), {
            "name": "Иван", "phone": "8 (900) 123-45-67", "email": "ivan@example.com",
            "delivery": "courier", "address": "ул. Ленина, 1",
        })
        order = Order.objects.get()
        self.assertRedirects(r, reverse("shop:order", args=["volt", order.number]))
        self.assertEqual(order.phone, "+79001234567")
        self.assertEqual(order.subtotal, p.price * 2)
        self.assertEqual(order.discount, p.price * 2 * 15 // 100)
        p.refresh_from_db()
        self.assertEqual(p.stock, stock - 2)
        self.assertFalse(self.client.session.get("cart_volt"))

    def test_courier_needs_address(self):
        self.add(self.product())
        r = self.client.post(reverse("shop:checkout", args=["volt"]), {
            "name": "Иван", "phone": "+79001234567", "email": "i@example.com", "delivery": "courier"})
        self.assertFormError(r.context["form"], "address", "Для курьерской доставки нужен адрес")
        self.assertFalse(Order.objects.exists())

    def test_foreign_order_page_hidden(self):
        self.add(self.product())
        self.client.post(reverse("shop:checkout", args=["volt"]), {
            "name": "Иван", "phone": "+79001234567", "email": "i@example.com", "delivery": "pickup"})
        number = Order.objects.get().number
        self.client.logout()  # новая сессия — чужой человек
        self.client.cookies.clear()
        self.assertEqual(self.client.get(reverse("shop:order", args=["volt", number])).status_code, 404)
