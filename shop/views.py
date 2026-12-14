from functools import wraps

from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Max, Min, Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .cart import Cart, Favorites
from .forms import CheckoutForm
from .models import Order, Product, Store
from .services import OutOfStock, place_order

SORTS = {
    "new": "-created",
    "popular": "-sold",
    "cheap": "price",
    "expensive": "-price",
}


def with_store(view):
    """Находит магазин по slug из URL и кладёт его в request.store."""
    @wraps(view)
    def wrapper(request, store_slug, *args, **kwargs):
        request.store = get_object_or_404(Store, slug=store_slug)
        return view(request, *args, **kwargs)
    return wrapper


def is_ajax(request):
    return request.headers.get("x-requested-with") == "fetch"


def back(request, fallback):
    """Возврат на страницу из поля next, только если она на нашем сайте."""
    nxt = request.POST.get("next", "")
    if nxt and url_has_allowed_host_and_scheme(nxt, {request.get_host()}):
        return redirect(nxt)
    return redirect(fallback, request.store.slug)


def index(request):
    stores = Store.objects.annotate(n=Count("products")).order_by("id")
    return render(request, "index.html", {"stores": stores})


@with_store
def store_home(request):
    store = request.store
    products = Product.objects.available().filter(store=store).select_related("category")
    return render(request, "shop/home.html", {
        "categories": store.categories.annotate(n=Count("products")),
        "new_products": products.filter(is_new=True)[:4],
        "hits": products.order_by("-sold")[:8],
        "sale": products.filter(old_price__isnull=False)[:4],
        "favs": Favorites(request, store),
    })


@with_store
def catalog(request):
    store = request.store
    qs = Product.objects.available().filter(store=store).select_related("category")
    bounds = qs.aggregate(lo=Min("price"), hi=Max("price"))

    q = request.GET.get("q", "").strip()
    cat = request.GET.get("cat", "")
    brands = request.GET.getlist("brand")
    sort = request.GET.get("sort", "popular")
    price_min = request.GET.get("min", "")
    price_max = request.GET.get("max", "")

    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(brand__icontains=q) | Q(description__icontains=q))
    if cat:
        qs = qs.filter(category__slug=cat)
    if brands:
        qs = qs.filter(brand__in=brands)
    if price_min.isdigit():
        qs = qs.filter(price__gte=int(price_min))
    if price_max.isdigit():
        qs = qs.filter(price__lte=int(price_max))
    if request.GET.get("sale"):
        qs = qs.filter(old_price__isnull=False)
    qs = qs.order_by(SORTS.get(sort, "-sold"), "id")

    page = Paginator(qs, 12).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)

    return render(request, "shop/catalog.html", {
        "page": page,
        "categories": store.categories.all(),
        "all_brands": (Product.objects.available().filter(store=store).exclude(brand="")
                       .values_list("brand", flat=True).distinct().order_by("brand")),
        "f": {"q": q, "cat": cat, "brands": brands, "sort": sort,
              "min": price_min, "max": price_max, "sale": request.GET.get("sale", "")},
        "bounds": bounds,
        "sorts": [("popular", "Популярные"), ("new", "Новинки"),
                  ("cheap", "Сначала дешевле"), ("expensive", "Сначала дороже")],
        "querystring": params.urlencode(),
        "favs": Favorites(request, store),
    })


@with_store
def product_detail(request, slug):
    product = get_object_or_404(Product.objects.available(), store=request.store, slug=slug)
    related = (Product.objects.available().filter(category=product.category)
               .exclude(id=product.id).order_by("-sold")[:4])
    return render(request, "shop/product.html", {
        "product": product,
        "related": related,
        "favs": Favorites(request, request.store),
    })


# ---------- корзина ----------

@require_POST
@with_store
def cart_add(request, product_id):
    product = get_object_or_404(Product.objects.available(), id=product_id, store=request.store)
    size = request.POST.get("size", "")
    if product.size_list and size not in product.size_list:
        if is_ajax(request):
            return JsonResponse({"ok": False, "error": "Выберите размер"}, status=400)
        messages.error(request, "Выберите размер")
        return redirect(product)
    if product.stock == 0:
        messages.error(request, "Товар закончился")
        return redirect(product)

    qty = max(1, int(request.POST.get("qty", 1) or 1))
    cart = Cart(request, request.store)
    cart.add(product, qty, size)
    if is_ajax(request):
        return JsonResponse({"ok": True, "count": len(cart), "name": product.name})
    messages.success(request, f"«{product.name}» в корзине")
    return back(request, "shop:cart")


@with_store
def cart_view(request):
    cart = Cart(request, request.store)
    return render(request, "shop/cart.html", {"lines": cart.lines(), "t": cart.totals()})


@require_POST
@with_store
def cart_update(request):
    cart = Cart(request, request.store)
    key = request.POST.get("key", "")
    action = request.POST.get("action")
    qty = cart.data.get(key, 0)
    if action == "inc":
        cart.set(key, qty + 1)
    elif action == "dec":
        cart.set(key, qty - 1)
    elif action == "remove":
        cart.remove(key)
    return redirect("shop:cart", request.store.slug)


@require_POST
@with_store
def cart_promo(request):
    cart = Cart(request, request.store)
    promo = cart.apply_promo(request.POST.get("code", ""))
    if promo:
        messages.success(request, f"Промокод применён: −{promo.percent}%")
    else:
        messages.error(request, "Промокод не найден или не действует в этом магазине")
    return redirect("shop:cart", request.store.slug)


# ---------- избранное ----------

@require_POST
@with_store
def fav_toggle(request, product_id):
    get_object_or_404(Product, id=product_id, store=request.store)
    favs = Favorites(request, request.store)
    added = favs.toggle(product_id)
    if is_ajax(request):
        return JsonResponse({"ok": True, "added": added, "count": len(favs)})
    return back(request, "shop:favorites")


@with_store
def favorites(request):
    favs = Favorites(request, request.store)
    products = Product.objects.available().filter(store=request.store, id__in=favs.ids)
    return render(request, "shop/favorites.html", {"products": products, "favs": favs})


# ---------- заказ ----------

@with_store
def checkout(request):
    cart = Cart(request, request.store)
    if not len(cart):
        return redirect("shop:cart", request.store.slug)

    form = CheckoutForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            order = place_order(cart, form.cleaned_data)
        except OutOfStock as e:
            messages.error(request, f"«{e.product.name}»: осталось только {e.product.stock} шт.")
            return redirect("shop:cart", request.store.slug)
        # показываем страницу заказа только тому, кто его оформил
        request.session.setdefault("my_orders", []).append(order.number)
        request.session.modified = True
        return redirect("shop:order", request.store.slug, order.number)

    delivery = form.data.get("delivery", "courier") if form.is_bound else "courier"
    return render(request, "shop/checkout.html", {
        "form": form, "lines": cart.lines(), "t": cart.totals(delivery),
    })


@with_store
def order_done(request, number):
    if number not in request.session.get("my_orders", []):
        raise Http404
    order = get_object_or_404(Order.objects.prefetch_related("items"),
                              number=number, store=request.store)
    return render(request, "shop/order_done.html", {"order": order})
