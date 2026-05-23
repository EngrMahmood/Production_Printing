from .models import ThemeSettings


def theme_settings(request):
    theme, _ = ThemeSettings.objects.get_or_create()
    default_main_nav = [
        {'name': 'Dashboard', 'url': '/dashboard/', 'active': False},
        {'name': 'Planning', 'url': '/planning/', 'active': False},
        {'name': 'QC', 'url': '/qc/', 'active': False},
        {'name': 'Production', 'url': '/production/', 'active': False},
        {'name': 'Global Theme', 'url': '/global-theme/', 'active': False},
    ]
    return {
        'theme': theme,
        'default_main_nav': default_main_nav,
    }
