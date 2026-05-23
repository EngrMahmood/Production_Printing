from django.http import HttpResponse
from accounts.decorators import role_required


@role_required('QC')
def qc_home(request):
    return HttpResponse(
        '<h1>QC Module</h1><p>This is the QC app home page.</p>'
    )
