from django.urls import path
from . import views

app_name = 'qc'

urlpatterns = [
    path('', views.qc_home, name='home'),
]
