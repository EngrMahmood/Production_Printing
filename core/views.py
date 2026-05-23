from django.contrib.auth import logout
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import PasswordResetView
from django.core.exceptions import PermissionDenied
from django.urls import reverse_lazy
from accounts.decorators import get_user_role
from .forms import UsernamePasswordResetForm


def home(request):
    if request.user.is_authenticated:
        return redirect('core:dashboard')
    return render(request, 'core/home.html')


def permission_denied_view(request, exception=None):
    role = get_user_role(request.user)
    return render(request, 'core/403.html', {'role': role}, status=403)


def logout_view(request):
    logout(request)
    return redirect('core:home')


class UsernamePasswordResetView(PasswordResetView):
    form_class = UsernamePasswordResetForm
    template_name = 'core/password_reset_form.html'
    email_template_name = 'core/password_reset_email.txt'
    subject_template_name = 'core/password_reset_subject.txt'
    success_url = reverse_lazy('core:password_reset_done')

    def form_valid(self, form):
        if getattr(form, 'user', None) and not form.user.email:
            form.save(
                request=self.request,
                subject_template_name=self.subject_template_name,
                email_template_name=self.email_template_name,
                from_email=None,
                extra_email_context=None,
            )
            return render(self.request, 'core/password_reset_done.html', {'reset_link': form.reset_link})
        return super().form_valid(form)


@login_required(login_url='core:login')
def dashboard(request):
    role = get_user_role(request.user)
    apps = []

    if request.user.is_staff or role == 'Planning':
        apps.append({'name': 'Planning', 'url': '/planning/'})
    if request.user.is_staff or role == 'QC':
        apps.append({'name': 'QC', 'url': '/qc/'})
    if request.user.is_staff or role == 'Production':
        apps.append({'name': 'Production', 'url': '/production/'})
    if request.user.is_staff or role == 'Global Theme':
        apps.append({'name': 'Global Theme', 'url': '/global-theme/'})
    if request.user.is_staff:
        apps.append({'name': 'User Management', 'url': '/accounts/list/'})

    if not apps:
        if role:
            message = 'Your account role is assigned, but no module access is configured yet. Please contact admin.'
        else:
            message = 'You do not have a role assigned yet. Please contact an admin to get access.'
    else:
        message = 'Choose a module to continue.'

    return render(request, 'core/dashboard.html', {'apps': apps, 'message': message, 'role': role})
