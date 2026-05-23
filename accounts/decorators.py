from functools import wraps
from django.contrib.auth import REDIRECT_FIELD_NAME
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied


def get_user_role(user):
    if not user.is_authenticated:
        return None
    profile = getattr(user, 'profile', None)
    if profile and profile.role:
        return profile.role.name
    return None


def role_required(role_names, allow_staff=True, login_url='core:login'):
    if isinstance(role_names, str):
        role_names = [role_names]
    allowed = {name.lower() for name in role_names}

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path(), login_url, REDIRECT_FIELD_NAME)

            if allow_staff and request.user.is_staff:
                return view_func(request, *args, **kwargs)

            role = get_user_role(request.user)
            if role and role.lower() in allowed:
                return view_func(request, *args, **kwargs)

            raise PermissionDenied

        return _wrapped

    return decorator


def roles_required(*role_names, allow_staff=True, login_url='core:login'):
    return role_required(role_names, allow_staff=allow_staff, login_url=login_url)
