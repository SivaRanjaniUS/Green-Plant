from django.urls import path
from . import checkout_views as views
from . import payment_views as payments

app_name = "orders"
urlpatterns = [
    path("", views.order_list, name="list"),
    path("razorpay/webhook/", payments.webhook, name="payment_webhook"),
    path("<uuid:public_id>/", views.order_detail, name="detail"),
    path("<uuid:public_id>/cancel/", views.cancel_unpaid, name="cancel_unpaid"),
    path("<uuid:public_id>/pay/", payments.start, name="payment_start"),
    path("<uuid:public_id>/payment/confirm/", payments.confirm, name="payment_confirm"),
    path("<uuid:public_id>/payment/check/", payments.check_status, name="payment_check"),
    path("<uuid:public_id>/receipt/", payments.receipt, name="receipt"),
]
