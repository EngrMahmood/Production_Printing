from django.db import models


class ThemeSettings(models.Model):
    site_name = models.CharField(max_length=100, default='Production Printing ERP')
    primary_color = models.CharField(max_length=7, default='#1d4ed8')
    secondary_color = models.CharField(max_length=7, default='#0f172a')
    accent_color = models.CharField(max_length=7, default='#2563eb')
    background_color = models.CharField(max_length=7, default='#f5f7fb')
    surface_color = models.CharField(max_length=7, default='#ffffff')
    text_color = models.CharField(max_length=7, default='#111827')
    muted_color = models.CharField(max_length=7, default='#6b7280')
    link_color = models.CharField(max_length=7, default='#1d4ed8')
    button_radius = models.PositiveIntegerField(default=12)
    font_family = models.CharField(max_length=120, default="'Segoe UI', Tahoma, Geneva, Verdana, sans-serif")
    logo_url = models.URLField(blank=True)
    updated = models.DateTimeField(auto_now=True)

    def __str__(self):
        return 'Global Theme Settings'

    def save(self, *args, **kwargs):
        if not self.pk:
            existing = ThemeSettings.objects.first()
            if existing is not None:
                self.pk = existing.pk
        super().save(*args, **kwargs)

    @classmethod
    def get_default(cls):
        return cls(
            site_name='Production Printing ERP',
            primary_color='#1d4ed8',
            secondary_color='#0f172a',
            accent_color='#2563eb',
            background_color='#f5f7fb',
            surface_color='#ffffff',
            text_color='#111827',
            muted_color='#6b7280',
            link_color='#1d4ed8',
            button_radius=12,
            font_family="'Segoe UI', Tahoma, Geneva, Verdana, sans-serif",
            logo_url='',
        )
