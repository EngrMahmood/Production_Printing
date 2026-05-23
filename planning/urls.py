from django.urls import path
from . import views

app_name = 'planning'

urlpatterns = [
    path('', views.planning_home, name='home'),
    path('orders/', views.order_list, name='order_list'),
    path('orders/create/', views.order_create, name='order_create'),
    path('orders/upload/', views.order_upload, name='order_upload'),
    path('orders/manual/', views.manual_po, name='manual_po'),
    path('orders/<int:doc_id>/review/', views.order_review, name='order_review'),
    path('orders/master-sku/', views.order_master_sku, name='order_master_sku'),
    path('orders/job-card/', views.order_job_card, name='order_job_card'),
    path('schedule/', views.schedule_view, name='schedule'),
    path('resources/', views.resources_view, name='resources'),
]
