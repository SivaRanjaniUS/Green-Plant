from django import forms
from django.core.exceptions import ValidationError
from .models import Enquiry


class EnquiryForm(forms.ModelForm):
    website = forms.CharField(required=False, widget=forms.HiddenInput)
    phone = forms.RegexField(
        regex=r"^[0-9]{10}$", max_length=10, min_length=10, label="Phone Number",
        error_messages={"invalid": "Enter a valid 10-digit phone number.", "min_length": "Enter exactly 10 digits.", "max_length": "Enter exactly 10 digits."},
        widget=forms.TextInput(attrs={"type": "tel", "inputmode": "numeric", "autocomplete": "tel", "pattern": "[0-9]{10}", "maxlength": "10", "minlength": "10"}),
    )
    message = forms.CharField(
        min_length=10, max_length=2000,
        error_messages={"min_length": "Please enter a message of at least 10 characters."},
        widget=forms.Textarea(attrs={"rows": 5, "minlength": "10", "maxlength": "2000"}),
    )

    class Meta:
        model = Enquiry
        fields = ("name", "phone", "email", "message")
        labels = {"email": "Email ID"}
        widgets = {
            "name": forms.TextInput(attrs={"autocomplete": "name"}),
            "email": forms.EmailInput(attrs={"autocomplete": "email"}),
        }

    def clean_message(self):
        message = self.cleaned_data["message"]
        if len([character for character in message if character.isalnum()]) < 5:
            raise ValidationError("Please enter a meaningful enquiry message.")
        return message

    def clean_website(self):
        if self.cleaned_data["website"]:
            raise ValidationError("Unable to submit the enquiry.")
        return ""
