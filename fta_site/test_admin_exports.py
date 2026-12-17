from io import BytesIO
from unittest.mock import patch
from xml.etree import ElementTree
from zipfile import ZipFile

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase
from django.urls import reverse

from reps.models import District


class AdminExcelExportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = get_user_model().objects.create_user(username='viewer', role='staff', is_staff=True)
        District.objects.bulk_create([
            District(name='Northern A', slug='northern-a'),
            District(name='Northern =B', slug='=northern-b'),
            District(name='Northern Closed', slug='northern-closed', is_active=False),
            District(name='Southern', slug='southern'),
        ])

    def setUp(self):
        self.export_url = reverse('admin_export_excel', args=['reps', 'district'])

    def test_read_only_admin_export_preserves_filters_and_includes_all_pages(self):
        self.staff.user_permissions.add(Permission.objects.get(
            content_type__app_label='reps', codename='view_district',
        ))
        self.client.force_login(self.staff)
        params = {'q': 'Northern', 'is_active__exact': '1', 'o': '-0'}
        with patch.object(admin.site.get_model_admin(District), 'list_per_page', 1):
            page = self.client.get(reverse('admin:reps_district_changelist'), {**params, 'p': '2'})
            self.assertContains(page, 'Export Excel')
            self.assertContains(page, f'href="{self.export_url}?is_active__exact=1&amp;o=-0&amp;q=Northern"')
            self.assertEqual(len(page.context['cl'].result_list), 1)
            response = self.client.get(self.export_url, params)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Disposition'], 'attachment; filename="reps-district.xlsx"')
        with ZipFile(BytesIO(b''.join(response.streaming_content))) as workbook:
            sheet = ElementTree.fromstring(workbook.read('xl/worksheets/sheet1.xml'))
        ns = {'sheet': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
        rows = sheet.findall('.//sheet:row', ns)
        self.assertEqual(len(rows), 3)
        self.assertEqual([cell.text for cell in rows[0].findall('.//sheet:t', ns)], ['Name', 'Slug', 'Order', 'Is active'])
        self.assertEqual(rows[1].find('.//sheet:t', ns).text, 'Northern A')
        self.assertEqual(rows[2].find('.//sheet:t', ns).text, 'Northern =B')
        slug = rows[2].find('sheet:c[@r="B3"]', ns)
        self.assertEqual(slug.get('t'), 'inlineStr')
        self.assertEqual(slug.find('.//sheet:t', ns).text, '=northern-b')

    def test_export_requires_admin_access_and_model_permission(self):
        self.assertEqual(self.client.get(self.export_url).status_code, 302)
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(self.export_url).status_code, 403)

    def test_unfiltered_export_includes_every_record(self):
        administrator = get_user_model().objects.create_superuser(username='administrator', role='admin')
        self.client.force_login(administrator)
        response = self.client.get(self.export_url)
        self.assertEqual(response.status_code, 200)
        with ZipFile(BytesIO(b''.join(response.streaming_content))) as workbook:
            sheet = workbook.read('xl/worksheets/sheet1.xml')
        for district in District.objects.all():
            self.assertIn(district.name.encode(), sheet)
