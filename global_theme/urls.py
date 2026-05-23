from django.urls import path
from . import views

app_name = 'global_theme'

urlpatterns = [
    path('', views.global_theme_home, name='home'),
    path('edit/', views.edit_theme, name='edit'),
]
