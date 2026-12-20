import logging
from django.contrib import admin, messages
from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone
from .models import Enquiry

logger = logging.getLogger(__name__)


@admin.register(Enquiry)
class EnquiryAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "phone", "created_at", "is_reviewed", "replied_at")
    list_filter = ("is_reviewed", "created_at", "replied_at")
    search_fields = ("name", "email", "phone", "message")
    readonly_fields = ("name", "email", "phone", "message", "created_at", "replied_at")
    actions = ["send_saved_reply"]

    def has_add_permission(self, request):
        return False

    def get_readonly_fields(self, request, obj=None):
        fields = super().get_readonly_fields(request, obj)
        return fields + ("reply_message",) if obj and obj.replied_at else fields

    @admin.action(description="Send saved reply to ONE selected enquiry", permissions=["change"])
    def send_saved_reply(self, request, queryset):
        if queryset.count() != 1:
            self.message_user(request, "Select exactly one enquiry.", level=messages.WARNING)
            return
        try:
            with transaction.atomic():
                enquiry = Enquiry.objects.select_for_update().get(pk=queryset.first().pk)
                if not self.has_change_permission(request, enquiry):
                    self.message_user(request, "Permission denied.", level=messages.ERROR)
                    return
                if enquiry.replied_at:
                    self.message_user(request, "A reply was already sent.", level=messages.WARNING)
                    return
                if len(enquiry.reply_message.strip()) < 10:
                    self.message_user(request, "Open the enquiry and save a reply of at least 10 characters first.", level=messages.WARNING)
                    return
                sent = send_mail("Green Plant — Reply to your enquiry", enquiry.reply_message,
                                 settings.DEFAULT_FROM_EMAIL, [enquiry.email], fail_silently=False)
                if sent != 1:
                    raise RuntimeError("Email backend did not accept reply")
                enquiry.is_reviewed = True
                enquiry.replied_at = timezone.now()
                enquiry.save(update_fields=["is_reviewed", "replied_at"])
        except Exception as exc:
            logger.warning("Enquiry reply email failed (%s)", type(exc).__name__)
            self.message_user(request, "Email could not be sent. Check Brevo and retry.", level=messages.ERROR)
            return
        self.message_user(request, "Reply accepted by email provider.", level=messages.SUCCESS)
