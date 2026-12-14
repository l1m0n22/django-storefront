from django.urls import path

from . import views

app_name = "shop"

urlpatterns = [
    path("", views.index, name="index"),
    path("<slug:store_slug>/", views.store_home, name="store_home"),
    path("<slug:store_slug>/catalog/", views.catalog, name="catalog"),
    path("<slug:store_slug>/p/<slug:slug>/", views.product_detail, name="product"),
    path("<slug:store_slug>/cart/", views.cart_view, name="cart"),
    path("<slug:store_slug>/cart/add/<int:product_id>/", views.cart_add, name="cart_add"),
    path("<slug:store_slug>/cart/update/", views.cart_update, name="cart_update"),
    path("<slug:store_slug>/cart/promo/", views.cart_promo, name="cart_promo"),
    path("<slug:store_slug>/favorites/", views.favorites, name="favorites"),
    path("<slug:store_slug>/favorites/<int:product_id>/", views.fav_toggle, name="fav_toggle"),
    path("<slug:store_slug>/checkout/", views.checkout, name="checkout"),
    path("<slug:store_slug>/order/<str:number>/", views.order_done, name="order"),
]
