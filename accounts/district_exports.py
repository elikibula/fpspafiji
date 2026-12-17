from io import BytesIO
from xml.sax.saxutils import escape

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate
from xlsxwriter import Workbook

from reps.models import District

from .permissions import is_national_administrator


HEADERS = ('Member', 'Email', 'School', 'Category', 'Age', 'Head Teacher Since', 'Experience', 'FTRA No.', 'Status')


def write_excel(output, title, rows):
    with Workbook(output, {'strings_to_formulas': False, 'strings_to_urls': False}) as workbook:
        workbook.set_properties({'title': title})
        sheet = workbook.add_worksheet('District Members')
        heading = workbook.add_format({'bold': True, 'bg_color': '#E2E8F0'})
        sheet.write_row(0, 0, HEADERS, heading)
        for row_index, row in enumerate(rows, start=1):
            sheet.write_row(row_index, 0, row)
        for column, width in enumerate((27, 35, 34, 20, 15, 21, 16, 19, 25)):
            sheet.set_column(column, column, width)
        sheet.freeze_panes(1, 0)


def write_pdf(output, title, rows):
    styles = getSampleStyleSheet()
    body_style = styles['BodyText']
    body_style.fontSize = 8
    body_style.leading = 10
    document = SimpleDocTemplate(
        output, pagesize=landscape(A4), title=title,
        leftMargin=30, rightMargin=30, topMargin=30, bottomMargin=30,
    )
    table_data = [tuple(Paragraph(heading, body_style) for heading in HEADERS)]
    table_data.extend(tuple(Paragraph(escape(str(value)), body_style) for value in row) for row in rows)
    table = LongTable(
        table_data,
        colWidths=(104, 130, 124, 65, 56, 70, 60, 70, 90),
        repeatRows=1,
        style=[
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#E2E8F0')),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'),
            ('LINEBELOW', (0, 0), (-1, -1), 0.25, colors.HexColor('#CBD5E1')),
        ],
    )
    document.build([Paragraph(escape(title), styles['Title']), table])


EXPORT_FORMATS = {
    'xlsx': (write_excel, 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'),
    'pdf': (write_pdf, 'application/pdf'),
}


@never_cache
@login_required
@require_safe
def district_members_export(request, district_id, file_format):
    user = request.user
    if user.role == 'district_staff':
        if user.assigned_district_id != district_id:
            raise PermissionDenied
    elif not is_national_administrator(user):
        raise PermissionDenied

    if file_format not in EXPORT_FORMATS:
        raise Http404
    write_export, content_type = EXPORT_FORMATS[file_format]
    district = get_object_or_404(District, pk=district_id)
    members = district.members.select_related('category').order_by('first_name', 'last_name', 'pk').iterator()
    rows = (
        (
            member.full_name or 'Unnamed member',
            member.email or '',
            member.school or '-',
            (member.category.name if member.category else '') or '-',
            member.age_display,
            member.start_year or '-',
            member.years_as_principal_display,
            member.ftra_register_num or '-',
            member.get_membership_status_display(),
        )
        for member in members
    )
    output = BytesIO()
    write_export(output, f'{district.name} Members', rows)
    output.seek(0)
    return FileResponse(
        output, as_attachment=True, filename=f'{district.slug}-members.{file_format}',
        content_type=content_type,
    )
