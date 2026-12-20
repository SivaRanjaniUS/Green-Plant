from django.contrib import messages
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods
from .enquiry_forms import EnquiryForm


@require_http_methods(["GET", "POST"])
def enquiry(request):
    form = EnquiryForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Thank you! Your enquiry has been recorded.")
        return redirect("core:enquiry")
    return render(request, "core/enquiry.html", {"form": form})
