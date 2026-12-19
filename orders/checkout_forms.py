from django import forms
from accounts.customer_models import Address, indian_phone


class CheckoutForm(forms.Form):
    address = forms.ModelChoiceField(queryset=Address.objects.none(), empty_label=None,
                                    widget=forms.RadioSelect, label="Delivery address")
    alternative_phone = forms.CharField(max_length=10, required=False, validators=[indian_phone],
                                        label="Alternative phone number (optional)",
                                        widget=forms.TextInput(attrs={"inputmode": "tel", "autocomplete": "tel-national"}))
    quote = forms.CharField(widget=forms.HiddenInput, max_length=10000)

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["address"].queryset = Address.objects.filter(user=user, country="India")
