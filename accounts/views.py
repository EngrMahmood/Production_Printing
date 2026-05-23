from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required, user_passes_test
from django.shortcuts import render, redirect
from .forms import RoleAwareUserCreationForm


def staff_required(view_func):
    return login_required(user_passes_test(lambda u: u.is_staff, login_url='core:login')(view_func), login_url='core:login')


@staff_required
def create_user(request):
    if request.method == 'POST':
        form = RoleAwareUserCreationForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('accounts:list')
    else:
        form = RoleAwareUserCreationForm()

    return render(request, 'accounts/user_create.html', {'form': form})


@staff_required
def user_list(request):
    User = get_user_model()
    users = User.objects.select_related('profile__role').all()
    return render(request, 'accounts/user_list.html', {'users': users})
