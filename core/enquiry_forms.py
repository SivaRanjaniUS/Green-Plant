from django import forms
from django.core.exceptions import ValidationError
from .models import Enquiry


class EnquiryForm(forms.ModelForm):
    # An invisible field catches simple automated submissions.
    website = forms.CharField(required=False, widget=forms.HiddenInput)

    class Meta:
        model = Enquiry
        fields = ("name", "phone", "email", "message")
        labels = {"phone": "Phone Number", "email": "Email ID"}
        widgets = {
            "name": forms.TextInput(attrs={"autocomplete": "name"}),
            "phone": forms.TextInput(attrs={"type": "tel", "autocomplete": "tel"}),
            "email": forms.EmailInput(attrs={"autocomplete": "email"}),
            "message": forms.Textarea(attrs={"rows": 5}),
        }

    def clean_phone(self):
        value = self.cleaned_data["phone"].strip()
        if any(c not in "+0123456789 -()" for c in value):
            raise ValidationError("Enter a valid phone number.")
        digits = "".join(c for c in value if c.isdigit())
        if not 7 <= len(digits) <= 15:
            raise ValidationError("Enter a phone number with 7 to 15 digits.")
        return value

    def clean_website(self):
        if self.cleaned_data["website"]:
            raise ValidationError("Unable to submit the enquiry.")
        return ""
