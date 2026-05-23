from django.contrib import admin
from .models import Order, POUpload, PoDocument


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('order_number', 'customer_name', 'quantity', 'due_date', 'status', 'created_at')
    list_filter = ('status', 'due_date')
    search_fields = ('order_number', 'customer_name', 'description')


@admin.register(POUpload)
class POUploadAdmin(admin.ModelAdmin):
    list_display = ('original_name', 'file', 'uploaded_at')
    readonly_fields = ('uploaded_at',)


@admin.register(PoDocument)
class PoDocumentAdmin(admin.ModelAdmin):
    list_display = ('po_number', 'created_at', 'extraction_status', 'uploaded_by')
    readonly_fields = ('created_at',)

    def po_number(self, obj):
        return obj.extracted_payload.get('po_number') if obj.extracted_payload else None
    po_number.short_description = 'PO Number'
