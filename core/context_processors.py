from .models import SiteSettings


def site_settings(request):

    settings = SiteSettings.objects.filter(pk=1).first()

    return {
        "site_settings": settings or SiteSettings()
    }