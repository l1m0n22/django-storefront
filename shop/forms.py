import re

from django import forms

from .models import Order


class CheckoutForm(forms.ModelForm):
    class Meta:
        model = Order
        fields = ["name", "phone", "email", "delivery", "address", "comment"]
        widgets = {
            "delivery": forms.RadioSelect,
            "comment": forms.Textarea(attrs={"rows": 3}),
            "phone": forms.TextInput(attrs={"placeholder": "+7 900 000-00-00"}),
        }

    def clean_phone(self):
        digits = re.sub(r"\D", "", self.cleaned_data["phone"])
        if len(digits) != 11 or digits[0] not in "78":
            raise forms.ValidationError("Введите российский номер: 11 цифр")
        return "+7" + digits[1:]

    def clean(self):
        data = super().clean()
        if data.get("delivery") == "courier" and not data.get("address"):
            self.add_error("address", "Для курьерской доставки нужен адрес")
        return data
