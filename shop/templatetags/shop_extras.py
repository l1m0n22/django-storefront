from django import template

register = template.Library()


@register.filter
def rub(value):
    """12990 -> «12 990 ₽» (с неразрывными пробелами)."""
    try:
        return f"{int(value):,}".replace(",", " ") + " ₽"
    except (TypeError, ValueError):
        return value


@register.filter
def initials(text):
    return "".join(w[0] for w in str(text).split()[:2]).upper()
