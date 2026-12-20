from django.urls import path
from . import views
from .enquiry_views import enquiry as enquiry_form

app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path("about-us/", views.content_page, {"slug": "about-us"}, name="about_us"),
    path("information/<slug:slug>/", views.content_page, name="content_page"),
    path("testimonials/", views.testimonials, name="testimonials"),
    path("enquiry/", enquiry_form, name="enquiry"),
]
