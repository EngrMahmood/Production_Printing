from django import forms
from django.core.exceptions import ValidationError
from django.forms.widgets import ClearableFileInput
from .models import Order


class OrderForm(forms.ModelForm):
    class Meta:
        model = Order
        fields = ['order_number', 'customer_name', 'description', 'quantity', 'due_date', 'status']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 4}),
            'due_date': forms.DateInput(attrs={'type': 'date'}),
        }


class POUploadForm(forms.Form):
    po_pdf = forms.FileField(
        widget=ClearableFileInput(attrs={'accept': 'application/pdf'}),
        label='PO PDF',
    )

    def clean_po_pdf(self):
        uploaded_file = self.cleaned_data.get('po_pdf')
        if uploaded_file and uploaded_file.content_type != 'application/pdf':
            raise ValidationError('Only PDF files are accepted.')
        return uploaded_file
