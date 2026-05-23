from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from .models import Role


class RoleAwareUserCreationForm(UserCreationForm):
    email = forms.EmailField(required=False, help_text='Optional')
    role = forms.ModelChoiceField(queryset=Role.objects.all(), required=False)

    class Meta:
        model = get_user_model()
        fields = ('username', 'email', 'role')

    def save(self, commit=True):
        user = super().save(commit=commit)
        role = self.cleaned_data.get('role')
        if role:
            profile = getattr(user, 'profile', None)
            if profile is not None:
                profile.role = role
                profile.save()
        return user
