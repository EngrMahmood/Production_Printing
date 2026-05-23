import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'production_printing.settings')
import django
django.setup()
from django.urls import get_resolver
resolver = get_resolver()
print('namespaces:', sorted(resolver.namespace_dict.keys()))
print('planning namespace registered:', 'planning' in resolver.namespace_dict)
print('qc namespace registered:', 'qc' in resolver.namespace_dict)
print('production namespace registered:', 'production' in resolver.namespace_dict)
print('global_theme namespace registered:', 'global_theme' in resolver.namespace_dict)
print('accounts namespace registered:', 'accounts' in resolver.namespace_dict)
