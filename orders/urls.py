from django.urls import path
from . import checkout_views as views

app_name = "orders"
urlpatterns = [
    path("", views.order_list, name="list"),
    path("<uuid:public_id>/", views.order_detail, name="detail"),
    path("<uuid:public_id>/cancel/", views.cancel_unpaid, name="cancel_unpaid"),
]
