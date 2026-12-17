from html import unescape
from io import BytesIO

from django.apps import apps
from django.contrib import admin
from django.contrib.admin.exceptions import NotRegistered
from django.contrib.admin.options import IncorrectLookupParameters
from django.contrib.admin.utils import display_for_field, display_for_value, label_for_field, lookup_field
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied
from django.db.models import BooleanField
from django.http import FileResponse, Http404, HttpResponseBadRequest
from django.utils.html import strip_tags
from django.utils.safestring import SafeData
from django.utils.text import capfirst
from django.views.decorators.http import require_safe
from xlsxwriter import Workbook


def cell_value(column, obj, model_admin):
    empty = model_admin.get_empty_value_display()
    try:
        field, attr, value = lookup_field(column, obj, model_admin)
    except ObjectDoesNotExist:
        return str(empty)

    if isinstance(field, BooleanField) and not field.choices:
        return value
    if field is None or field.auto_created:
        attr = attr.fget if isinstance(attr, property) else attr
        if getattr(attr, 'boolean', False):
            return value
        display = display_for_value(value, getattr(attr, 'empty_value_display', empty))
    else:
        display = display_for_field(value, field, empty, avoid_link=True)
    return unescape(strip_tags(display)).strip() if isinstance(display, SafeData) else str(display)


def add_sheet(workbook, headers, heading):
    sheet = workbook.add_worksheet()
    sheet.set_column(0, len(headers) - 1, 24)
    sheet.write_row(0, 0, headers, heading)
    sheet.freeze_panes(1, 0)
    return sheet


@require_safe
def export_changelist(request, app_label, model_name):
    try:
        model_admin = admin.site.get_model_admin(apps.get_model(app_label, model_name))
    except (LookupError, NotRegistered) as exc:
        raise Http404 from exc
    if not model_admin.has_view_or_change_permission(request):
        raise PermissionDenied

    try:
        changelist = model_admin.get_changelist_instance(request)
    except IncorrectLookupParameters:
        return HttpResponseBadRequest('The admin list filters are invalid.')

    columns = [column for column in changelist.list_display if column != 'action_checkbox']
    headers = [str(capfirst(label_for_field(column, changelist.model, model_admin))) for column in columns]
    output = BytesIO()
    with Workbook(output, {
        'constant_memory': True,
        'strings_to_formulas': False,
        'strings_to_urls': False,
    }) as workbook:
        heading = workbook.add_format({'bold': True, 'bg_color': '#E2E8F0'})
        sheet = add_sheet(workbook, headers, heading)
        for row_index, obj in enumerate(changelist.queryset.iterator(chunk_size=1000)):
            row = row_index % (sheet.xls_rowmax - 1) + 1
            if row == 1 and row_index:
                sheet = add_sheet(workbook, headers, heading)
            sheet.write_row(row, 0, [cell_value(column, obj, model_admin) for column in columns])

    output.seek(0)
    return FileResponse(
        output,
        as_attachment=True,
        filename=f'{app_label}-{model_name}.xlsx',
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
