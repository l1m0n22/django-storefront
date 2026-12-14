from django.contrib import admin

from .models import Category, Order, OrderItem, Product, PromoCode, Store


class CategoryInline(admin.TabularInline):
    model = Category
    extra = 0
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Store)
class StoreAdmin(admin.ModelAdmin):
    list_display = ["name", "slug", "theme"]
    prepopulated_fields = {"slug": ("name",)}
    inlines = [CategoryInline]


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ["name", "store", "category", "brand", "price", "old_price", "stock", "sold", "is_active"]
    list_filter = ["store", "category", "is_active", "is_new"]
    list_editable = ["price", "stock", "is_active"]
    search_fields = ["name", "brand"]
    prepopulated_fields = {"slug": ("name",)}


@admin.register(PromoCode)
class PromoCodeAdmin(admin.ModelAdmin):
    list_display = ["code", "percent", "store", "is_active"]


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ["product", "name", "size", "price", "qty"]
    can_delete = False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ["number", "store", "name", "phone", "total", "status", "created"]
    list_filter = ["store", "status", "delivery"]
    list_editable = ["status"]
    search_fields = ["number", "name", "phone", "email"]
    readonly_fields = ["number", "subtotal", "discount", "delivery_price", "total", "promo", "created"]
    inlines = [OrderItemInline]
