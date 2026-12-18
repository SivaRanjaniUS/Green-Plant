from django.urls import path
from . import views

app_name = "catalog"

urlpatterns = [
    path("", views.shop, name="shop"),
    path("search/", views.search, name="search"),
    path("category/<slug:slug>/", views.category_products, name="category"),
    path("category/<slug:category_slug>/<slug:type_slug>/", views.type_products, name="product_type"),
    path("product/<slug:slug>/", views.product_detail, name="product_detail"),
]
