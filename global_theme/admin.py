from django.contrib import admin
from .models import ThemeSettings


@admin.register(ThemeSettings)
class ThemeSettingsAdmin(admin.ModelAdmin):
    list_display = ('site_name', 'primary_color', 'accent_color', 'updated')
    fieldsets = (
        (None, {'fields': ('site_name', 'logo_url')}),
        ('Colors', {'fields': ('primary_color', 'secondary_color', 'accent_color', 'background_color', 'surface_color', 'text_color', 'muted_color', 'link_color')}),
        ('Typography', {'fields': ('font_family', 'button_radius')}),
    )
