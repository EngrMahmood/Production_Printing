from django.http import HttpResponse
from accounts.decorators import role_required


@role_required('Production')
def production_home(request):
    return HttpResponse(
        '<h1>Production Module</h1><p>This is the Production app home page.</p>'
    )
