import secrets

from django.db import models
from django.urls import reverse


class Store(models.Model):
    """Отдельный магазин-витрина. У каждого своя тема оформления."""

    THEMES = [
        ("volt", "Volt — электроника, тёмная"),
        ("maison", "Maison — одежда, редакционная"),
        ("haus", "Haus — дом и интерьер, тёплая"),
    ]

    name = models.CharField("Название", max_length=60)
    slug = models.SlugField(unique=True)
    theme = models.CharField("Тема", max_length=20, choices=THEMES)
    tagline = models.CharField("Слоган", max_length=200)
    description = models.TextField("Описание", blank=True)

    class Meta:
        verbose_name = "магазин"
        verbose_name_plural = "магазины"

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("shop:store_home", args=[self.slug])


class Category(models.Model):
    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name="categories")
    name = models.CharField("Название", max_length=80)
    slug = models.SlugField()
    order = models.PositiveSmallIntegerField("Порядок", default=0)

    class Meta:
        verbose_name = "категория"
        verbose_name_plural = "категории"
        ordering = ["order", "name"]
        constraints = [models.UniqueConstraint(fields=["store", "slug"], name="uniq_category_slug")]

    def __str__(self):
        return f"{self.store} / {self.name}"


class ProductQuerySet(models.QuerySet):
    def available(self):
        return self.filter(is_active=True)


class Product(models.Model):
    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name="products")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    name = models.CharField("Название", max_length=150)
    slug = models.SlugField(max_length=160)
    brand = models.CharField("Бренд", max_length=60, blank=True)
    description = models.TextField("Описание", blank=True)
    price = models.PositiveIntegerField("Цена, ₽")
    old_price = models.PositiveIntegerField("Старая цена, ₽", null=True, blank=True)
    stock = models.PositiveIntegerField("Остаток", default=10)
    sizes = models.CharField("Размеры через запятую", max_length=100, blank=True,
                             help_text="Например: XS,S,M,L. Пусто — товар без размеров.")
    specs = models.JSONField("Характеристики", default=dict, blank=True)
    image = models.ImageField("Фото", upload_to="products/", blank=True)
    hue = models.PositiveSmallIntegerField("Оттенок плашки (0–360)", default=210,
                                           help_text="Цвет заглушки, пока нет фото.")
    is_new = models.BooleanField("Новинка", default=False)
    is_active = models.BooleanField("В продаже", default=True)
    sold = models.PositiveIntegerField("Продано (для сортировки)", default=0)
    created = models.DateTimeField(auto_now_add=True)

    objects = ProductQuerySet.as_manager()

    class Meta:
        verbose_name = "товар"
        verbose_name_plural = "товары"
        ordering = ["-created"]
        constraints = [models.UniqueConstraint(fields=["store", "slug"], name="uniq_product_slug")]
        indexes = [models.Index(fields=["store", "is_active", "price"])]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("shop:product", args=[self.store.slug, self.slug])

    @property
    def size_list(self):
        return [s.strip() for s in self.sizes.split(",") if s.strip()]

    @property
    def discount_percent(self):
        if self.old_price and self.old_price > self.price:
            return round(100 - self.price * 100 / self.old_price)
        return 0


class PromoCode(models.Model):
    code = models.CharField("Код", max_length=30, unique=True)
    percent = models.PositiveSmallIntegerField("Скидка, %")
    store = models.ForeignKey(Store, on_delete=models.CASCADE, null=True, blank=True,
                              help_text="Пусто — действует во всех магазинах.")
    is_active = models.BooleanField("Активен", default=True)

    class Meta:
        verbose_name = "промокод"
        verbose_name_plural = "промокоды"

    def __str__(self):
        return f"{self.code} (−{self.percent}%)"


def make_order_number():
    return secrets.token_hex(4).upper()


class Order(models.Model):
    DELIVERY = [("courier", "Курьер"), ("pickup", "Самовывоз")]
    STATUS = [
        ("new", "Новый"),
        ("paid", "Оплачен"),
        ("shipped", "Отправлен"),
        ("done", "Выполнен"),
        ("cancelled", "Отменён"),
    ]

    store = models.ForeignKey(Store, on_delete=models.PROTECT, related_name="orders")
    number = models.CharField("Номер", max_length=12, unique=True, default=make_order_number)
    name = models.CharField("Имя", max_length=100)
    phone = models.CharField("Телефон", max_length=30)
    email = models.EmailField("Email")
    delivery = models.CharField("Доставка", max_length=10, choices=DELIVERY, default="courier")
    address = models.CharField("Адрес", max_length=250, blank=True)
    comment = models.TextField("Комментарий", blank=True)
    promo = models.CharField("Промокод", max_length=30, blank=True)
    subtotal = models.PositiveIntegerField("Товары, ₽")
    discount = models.PositiveIntegerField("Скидка, ₽", default=0)
    delivery_price = models.PositiveIntegerField("Доставка, ₽", default=0)
    total = models.PositiveIntegerField("Итого, ₽")
    status = models.CharField("Статус", max_length=10, choices=STATUS, default="new")
    created = models.DateTimeField("Создан", auto_now_add=True)

    class Meta:
        verbose_name = "заказ"
        verbose_name_plural = "заказы"
        ordering = ["-created"]

    def __str__(self):
        return f"Заказ {self.number}"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True)
    name = models.CharField(max_length=150)  # копия на момент заказа
    size = models.CharField(max_length=10, blank=True)
    price = models.PositiveIntegerField()
    qty = models.PositiveIntegerField()

    @property
    def line_total(self):
        return self.price * self.qty
