from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import PasswordResetForm
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

UserModel = get_user_model()


class UsernamePasswordResetForm(forms.Form):
    username = forms.CharField(max_length=254, label='Username')

    def clean_username(self):
        username = self.cleaned_data['username']
        try:
            self.user = UserModel.objects.get(username=username)
        except UserModel.DoesNotExist:
            raise ValidationError('No account was found with that username.')
        return username

    def get_reset_link(self, request):
        uid = urlsafe_base64_encode(force_bytes(self.user.pk))
        token = default_token_generator.make_token(self.user)
        return request.build_absolute_uri(
            reverse('core:password_reset_confirm', kwargs={'uidb64': uid, 'token': token})
        )

    def save(self, domain_override=None, subject_template_name=None, email_template_name=None,
             use_https=False, token_generator=default_token_generator,
             from_email=None, request=None, html_email_template_name=None,
             extra_email_context=None):
        if not hasattr(self, 'user'):
            return None

        if self.user.email:
            reset_form = PasswordResetForm({'email': self.user.email})
            reset_form.is_valid()
            return reset_form.save(
                domain_override=domain_override,
                subject_template_name=subject_template_name,
                email_template_name=email_template_name,
                use_https=use_https,
                token_generator=token_generator,
                from_email=from_email,
                request=request,
                html_email_template_name=html_email_template_name,
                extra_email_context=extra_email_context,
            )

        self.reset_link = self.get_reset_link(request)
        return self.reset_link
