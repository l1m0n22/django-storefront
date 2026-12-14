from .cart import Cart, Favorites


def store_context(request):
    """Кладёт в шаблоны счётчики корзины и избранного текущего магазина."""
    store = getattr(request, "store", None)
    if not store:
        return {}
    return {
        "cart_count": len(Cart(request, store)),
        "fav_count": len(Favorites(request, store)),
    }
