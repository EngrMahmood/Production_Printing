from django.shortcuts import render, redirect
from django.urls import reverse
from .models import ThemeSettings
from accounts.decorators import role_required


def global_theme_home(request):
    return render(request, 'global_theme/home.html')


@role_required('Global Theme')
def edit_theme(request):
    theme, _ = ThemeSettings.objects.get_or_create()
    return redirect(reverse('admin:global_theme_themesettings_change', args=[theme.pk]))
