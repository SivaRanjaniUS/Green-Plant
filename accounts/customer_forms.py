from django import forms
from django.contrib.auth import get_user_model
from .customer_models import Address, indian_phone


class CustomerProfileForm(forms.ModelForm):
    first_name = forms.CharField(max_length=150, required=True, label="First name")
    phone = forms.CharField(max_length=10, required=False, validators=[indian_phone],
                           widget=forms.TextInput(attrs={"autocomplete": "tel-national", "inputmode": "tel"}))

    class Meta:
        model = get_user_model()
        fields = ("first_name", "last_name", "phone")


class AddressForm(forms.ModelForm):
    make_default = forms.BooleanField(required=False, label="Use as my default address")

    class Meta:
        model = Address
        fields = ("full_name", "phone", "address_line1", "address_line2", "city", "state", "postal_code")
        labels = {
            "full_name": "Recipient name",
            "phone": "Mobile number",
            "address_line1": "House / flat number and street",
            "address_line2": "Area / landmark (optional)",
            "postal_code": "PIN code",
        }
        widgets = {
            "phone": forms.TextInput(attrs={"inputmode": "tel", "autocomplete": "tel-national"}),
            "postal_code": forms.TextInput(attrs={"inputmode": "numeric", "autocomplete": "postal-code"}),
        }
