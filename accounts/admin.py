from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User
from .forms import CustomUserCreationForm, CustomUserChangeForm


@admin.register(User)
class CustomUserAdmin(UserAdmin):

    model = User
    add_form = CustomUserCreationForm
    form = CustomUserChangeForm

    list_display = (
        "email",
        "first_name",
        "is_active",
        "is_staff",
        "email_verified_at",
        "wholesale_eligible",
    )

    list_filter = (
        "is_active",
        "is_staff",
        "is_superuser",
        "wholesale_eligible",
    )

    search_fields = ("email", "first_name", "last_name", "phone")

    ordering = ("-date_joined",)

    readonly_fields = (
        "last_login",
        "date_joined",
        "email_verified_at",
    )

    fieldsets = (
        (None, {
            "fields": ("email", "password")
        }),
        ("Personal Information", {
            "fields": ("first_name", "last_name", "phone")
        }),
        ("Account Status", {
            "fields": ("email_verified_at", "wholesale_eligible")
        }),
        ("Permissions", {
            "fields": (
                "is_active",
                "is_staff",
                "is_superuser",
                "groups",
                "user_permissions",
            )
        }),
        ("Important Dates", {
            "fields": ("last_login", "date_joined")
        }),
    )

    add_fieldsets = (
        (None, {
            "classes": ("wide",),
            "fields": ("email", "password1", "password2"),
        }),
    )

    def get_readonly_fields(self, request, obj=None):
        if obj:
            return (*self.readonly_fields, "email")

        return self.readonly_fields

# Sessions 13-14: read-only staff address access
from . import customer_admin
