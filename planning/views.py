from decimal import Decimal, InvalidOperation
from django.contrib import messages
from django.core.files.base import ContentFile
from django.shortcuts import render, redirect
from django.utils import timezone
from accounts.decorators import role_required
from .forms import OrderForm, POUploadForm
from .models import Order, PoDocument
from .po_extractor import extract_po_from_pdf


def get_planning_header_context(main_active='Planning', secondary_nav=None, tertiary_nav=None):
    main_nav = [
        {'name': 'Dashboard', 'url': '/dashboard/', 'active': main_active == 'Dashboard'},
        {'name': 'Planning', 'url': '/planning/', 'active': main_active == 'Planning'},
        {'name': 'QC', 'url': '/qc/', 'active': main_active == 'QC'},
        {'name': 'Production', 'url': '/production/', 'active': main_active == 'Production'},
        {'name': 'Global Theme', 'url': '/global-theme/', 'active': main_active == 'Global Theme'},
    ]
    context = {'main_nav': main_nav}
    if secondary_nav is not None:
        context['secondary_nav'] = secondary_nav
    if tertiary_nav is not None:
        context['tertiary_nav'] = tertiary_nav
    return context


def build_order_page_nav(active_section='po-intake'):
    secondary_nav = [
        {'name': 'PO intake', 'url': '/planning/orders/', 'active': active_section == 'po-intake'},
        {'name': 'Master SKU', 'url': '/planning/orders/master-sku/', 'active': active_section == 'master-sku'},
        {'name': 'Job Card', 'url': '/planning/orders/job-card/', 'active': active_section == 'job-card'},
    ]
    tertiary_nav = None
    if active_section in ['po-intake', 'po-upload', 'manual-po']:
        tertiary_nav = [
            {'name': 'PO Upload', 'url': '/planning/orders/upload/', 'active': active_section == 'po-upload'},
            {'name': 'Manual PO', 'url': '/planning/orders/manual/', 'active': active_section == 'manual-po'},
        ]
    return secondary_nav, tertiary_nav


def build_schedule_page_nav():
    secondary_nav = [
        {'name': 'Daily', 'url': '/planning/schedule/', 'active': True},
        {'name': 'Weekly', 'url': '/planning/schedule/?view=weekly', 'active': False},
        {'name': 'Monthly', 'url': '/planning/schedule/?view=monthly', 'active': False},
        {'name': 'Gantt', 'url': '/planning/schedule/?view=gantt', 'active': False},
    ]
    tertiary_nav = [
        {
            'name': 'Actions',
            'dropdown': [
                {'name': 'Publish Schedule', 'url': '/planning/schedule/publish/'},
                {'name': 'Export PDF', 'url': '/planning/schedule/export/'},
                {'name': 'Sync Calendar', 'url': '/planning/schedule/sync/'},
            ],
        },
        {'name': 'Filters', 'url': '/planning/schedule/?panel=filters', 'active': False},
        {'name': 'Settings', 'url': '/planning/schedule/?panel=settings', 'active': False},
    ]
    return secondary_nav, tertiary_nav


def build_resource_page_nav():
    secondary_nav = [
        {'name': 'Machines', 'url': '/planning/resources/', 'active': True},
        {'name': 'Staff', 'url': '/planning/resources/?tab=staff', 'active': False},
        {'name': 'Materials', 'url': '/planning/resources/?tab=materials', 'active': False},
        {'name': 'Capacity', 'url': '/planning/resources/?tab=capacity', 'active': False},
    ]
    tertiary_nav = [
        {
            'name': 'Actions',
            'dropdown': [
                {'name': 'Add Resource', 'url': '/planning/resources/add/'},
                {'name': 'Import Resources', 'url': '/planning/resources/import/'},
                {'name': 'Export Resources', 'url': '/planning/resources/export/'},
            ],
        },
        {'name': 'Filters', 'url': '/planning/resources/?panel=filters', 'active': False},
        {'name': 'Settings', 'url': '/planning/resources/?panel=settings', 'active': False},
    ]
    return secondary_nav, tertiary_nav


def _clean_number(raw_value):
    if raw_value is None:
        return None
    text = str(raw_value).strip().replace(',', '')
    if not text:
        return None
    return text


def _to_int(raw_value):
    cleaned = _clean_number(raw_value)
    if cleaned is None:
        return None
    try:
        return int(float(cleaned))
    except (ValueError, TypeError):
        return None


def _to_decimal(raw_value):
    cleaned = _clean_number(raw_value)
    if cleaned is None:
        return None
    try:
        return Decimal(cleaned)
    except (InvalidOperation, ValueError, TypeError):
        return None


def _format_decimal_string(raw_value):
    if raw_value is None:
        return None
    value = _to_decimal(raw_value)
    if value is None:
        return None
    if value == value.to_integral_value():
        return str(int(value))
    normalized = value.normalize()
    text = format(normalized, 'f').rstrip('0').rstrip('.')
    return text or '0'


def _sku_key(sku):
    if not sku:
        return ''
    return str(sku).strip().upper()


def _sync_repeat_jobs_from_po(po_doc, actor=None):
    return {'created': 0, 'updated': 0, 'missing_recipe': 0}


@role_required('Planning')
def planning_home(request):
    order_count = Order.objects.count()
    open_orders = Order.objects.exclude(status=Order.STATUS_COMPLETED).count()
    context = get_planning_header_context()
    context.update({
        'order_count': order_count,
        'open_orders': open_orders,
    })
    return render(request, 'planning/home.html', context)


@role_required('Planning')
def order_list(request, active_section='po-intake'):
    orders = Order.objects.all()
    upload_form = POUploadForm(request.POST or None, request.FILES or None)
    upload_success = False
    uploaded_item = None

    if request.method == 'POST' and upload_form.is_valid():
        pdf_file = upload_form.cleaned_data['po_pdf']
        try:
            extracted = extract_po_from_pdf(pdf_file)
        except ValueError as exc:
            messages.error(request, f'Extraction failed: {exc}')
            extracted = None
        except Exception as exc:
            messages.error(request, f'Unexpected error reading PDF: {exc}')
            extracted = None

        if extracted is not None:
            pdf_file.seek(0)
            po_number = (extracted.get('po_number') or '').strip()
            existing_doc = None
            if po_number:
                existing_doc = PoDocument.objects.filter(
                    extracted_payload__po_number=po_number
                ).order_by('-id').first()

            if existing_doc:
                existing_doc.po_file = pdf_file
                existing_doc.extracted_payload = extracted
                existing_doc.extraction_status = 'processed'
                existing_doc.uploaded_by = request.user
                existing_doc.save(update_fields=['po_file', 'extracted_payload', 'extraction_status', 'uploaded_by'])
                uploaded_item = existing_doc
                messages.success(request, f'PO {po_number or "?"} updated successfully.')
            else:
                uploaded_item = PoDocument.objects.create(
                    po_file=pdf_file,
                    extracted_payload=extracted,
                    extraction_status='processed',
                    uploaded_by=request.user,
                )
                messages.success(request, f'PO {po_number or "?"} uploaded and extracted successfully.')

            return redirect('core:planning:order_review', doc_id=uploaded_item.id)

    uploads = PoDocument.objects.order_by('-created_at')[:6]
    secondary_nav, tertiary_nav = build_order_page_nav(active_section)
    context = get_planning_header_context(main_active='Planning', secondary_nav=secondary_nav, tertiary_nav=tertiary_nav)
    context.update({
        'orders': orders,
        'upload_form': upload_form,
        'upload_success': upload_success,
        'uploaded_item': uploaded_item,
        'uploads': uploads,
    })
    return render(request, 'planning/orders_list.html', context)


@role_required('Planning')
def order_create(request):
    if request.method == 'POST':
        form = OrderForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('/planning/orders/')
    else:
        form = OrderForm()

    secondary_nav, tertiary_nav = build_order_page_nav('po-intake')
    context = get_planning_header_context(main_active='Planning', secondary_nav=secondary_nav, tertiary_nav=tertiary_nav)
    context.update({'form': form})
    return render(request, 'planning/order_create.html', context)


@role_required('Planning')
def order_upload(request):
    return order_list(request, active_section='po-upload')


@role_required('Planning')
def manual_po(request):
    secondary_nav, tertiary_nav = build_order_page_nav('manual-po')
    if request.method == 'POST':
        po_number = (request.POST.get('po_number') or '').strip()
        pr_number = (request.POST.get('pr_number') or '').strip()

        if not po_number and not pr_number:
            messages.error(request, 'Either a PO Number or a PR Number is required.')
            return redirect('/planning/orders/manual/')

        items = []
        line_indexes = request.POST.getlist('item_index')
        for index in line_indexes:
            sku = (request.POST.get(f'manual_sku_{index}') or '').strip()
            if not sku:
                continue
            quantity = _to_int(request.POST.get(f'manual_quantity_{index}'))
            if quantity is None:
                messages.error(request, f'Quantity must be a valid number for line {index}.')
                return redirect('/planning/orders/manual/')

            unit_cost = _to_decimal(request.POST.get(f'manual_unit_cost_{index}'))
            if unit_cost is None:
                messages.error(request, f'Unit cost must be a valid number for line {index}.')
                return redirect('/planning/orders/manual/')

            net_total = None
            if quantity is not None and unit_cost is not None:
                net_total = unit_cost * Decimal(quantity)

            item = {
                'sku': sku,
                'job_name': (request.POST.get(f'manual_job_name_{index}') or '').strip() or sku,
                'quantity': quantity,
                'unit': (request.POST.get(f'manual_unit_{index}') or '').strip() or 'Pcs',
                'delivery_date': (request.POST.get(f'manual_delivery_date_{index}') or '').strip() or '',
                'unit_cost': _format_decimal_string(unit_cost),
                'net_total': _format_decimal_string(net_total),
            }
            items.append(item)

        if not items:
            messages.error(request, 'At least one PO line is required.')
            return redirect('/planning/orders/manual/')

        sku_keys = [_sku_key(item['sku']) for item in items if item.get('sku')]
        duplicate_sku_keys = [sku for sku in sku_keys if sku_keys.count(sku) > 1]
        if duplicate_sku_keys:
            messages.error(request, 'Duplicate SKUs are not allowed within the same PO. Please remove duplicate lines before saving.')
            return redirect('/planning/orders/manual/')

        supplier_name = (request.POST.get('supplier_name') or '').strip() or 'UTOPIA PRINTING & PACKAGING'
        buyer_name = (request.POST.get('buyer_name') or '').strip() or 'UTOPIA INDUSTRIES (PVT.) LTD.'
        grand_total = sum((Decimal(item['net_total']) if item.get('net_total') not in (None, '') else Decimal('0')) for item in items)

        payload = {
            'po_number': po_number,
            'pr_number': pr_number,
            'po_date': (request.POST.get('po_date') or '').strip(),
            'approval_date': (request.POST.get('approval_date') or '').strip(),
            'department': (request.POST.get('department') or '').strip(),
            'delivery_location': (request.POST.get('delivery_location') or '').strip(),
            'supplier_name': supplier_name,
            'buyer_name': buyer_name,
            'grand_total': _format_decimal_string(grand_total),
            'items': items,
            'source_item_count': len(items),
        }

        manual_file = ContentFile(b'', name=f'manual_po_{po_number or pr_number}_{timezone.now().strftime("%Y%m%d%H%M%S")}.txt')
        po_doc = PoDocument.objects.create(
            po_file=manual_file,
            extracted_payload=payload,
            extraction_status='processed',
            uploaded_by=request.user,
        )

        sync_result = _sync_repeat_jobs_from_po(po_doc, actor=request.user)
        ref_label = f'PO {po_number}' if po_number else f'PR {pr_number}'
        messages.success(request, f'Manual {ref_label} created with {len(items)} line(s).')
        if sync_result['created'] or sync_result['updated']:
            messages.success(request, f'Draft planning jobs synced from PO lines: created {sync_result['created']}, updated {sync_result['updated']}.')
        if sync_result['missing_recipe']:
            messages.warning(request, f'SKU(s) pending approved master data: {sync_result['missing_recipe']}.')
        return redirect('core:planning:order_review', doc_id=po_doc.id)

    context = get_planning_header_context(main_active='Planning', secondary_nav=secondary_nav, tertiary_nav=tertiary_nav)
    line_indexes = range(1, 7)
    context.update({
        'upload_form': POUploadForm(),
        'uploads': PoDocument.objects.order_by('-created_at')[:6],
        'line_indexes': line_indexes,
        'next_line_index': 7,
    })
    return render(request, 'planning/manual_po.html', context)


@role_required('Planning')
def order_review(request, doc_id):
    po_doc = PoDocument.objects.filter(id=doc_id).first()
    if not po_doc:
        messages.error(request, 'Uploaded PO document not found.')
        return redirect('/planning/orders/')

    secondary_nav, tertiary_nav = build_order_page_nav('po-upload')
    context = get_planning_header_context(main_active='Planning', secondary_nav=secondary_nav, tertiary_nav=tertiary_nav)
    context.update({
        'po_doc': po_doc,
    })
    return render(request, 'planning/order_review.html', context)


@role_required('Planning')
def order_master_sku(request):
    secondary_nav, tertiary_nav = build_order_page_nav('master-sku')
    context = get_planning_header_context(main_active='Planning', secondary_nav=secondary_nav, tertiary_nav=tertiary_nav)
    return render(request, 'planning/master_sku.html', context)


@role_required('Planning')
def order_job_card(request):
    secondary_nav, tertiary_nav = build_order_page_nav('job-card')
    context = get_planning_header_context(main_active='Planning', secondary_nav=secondary_nav, tertiary_nav=tertiary_nav)
    return render(request, 'planning/job_card.html', context)


@role_required('Planning')
def schedule_view(request):
    secondary_nav, tertiary_nav = build_schedule_page_nav()
    context = get_planning_header_context(main_active='Planning', secondary_nav=secondary_nav, tertiary_nav=tertiary_nav)
    return render(request, 'planning/schedule.html', context)


@role_required('Planning')
def resources_view(request):
    secondary_nav, tertiary_nav = build_resource_page_nav()
    context = get_planning_header_context(main_active='Planning', secondary_nav=secondary_nav, tertiary_nav=tertiary_nav)
    return render(request, 'planning/resources.html', context)
