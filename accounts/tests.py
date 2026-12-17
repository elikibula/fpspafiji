from datetime import date, timedelta
from io import BytesIO
from urllib.parse import urlsplit
from zipfile import ZipFile

from django.core import mail
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from membership.models import Member, MemberCategory, MembershipApprovalAudit
from reps.models import District, DistrictRepresentative
from accounts.forms import MemberRegistrationForm


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    REGISTRATION_NOTIFICATION_EMAILS=["staff@example.com"],
)
class RegistrationNotificationTests(TestCase):
    def test_registration_sends_staff_notification_email(self):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                reverse("register"),
                {
                    "username": "newmember",
                    "email": "newmember@example.com",
                    "first_name": "New",
                    "last_name": "Member",
                    "password1": "StrongPass123!",
                    "password2": "StrongPass123!",
                },
            )

        self.assertRedirects(response, reverse("complete_member_profile"))
        self.assertEqual(len(mail.outbox), 1)

        notification = mail.outbox[0]
        self.assertEqual(notification.to, ["staff@example.com"])
        self.assertIn("New FHTA user registered", notification.subject)
        self.assertIn("Username: newmember", notification.body)
        self.assertIn("Email: newmember@example.com", notification.body)

    def test_staff_dashboard_shows_recent_registration_notification(self):
        User = get_user_model()
        staff = User.objects.create_user(
            username="staffuser",
            email="staff@example.com",
            password="StrongPass123!",
            first_name="Staff",
            last_name="User",
            role="staff",
        )
        User.objects.create_user(
            username="freshmember",
            email="freshmember@example.com",
            password="StrongPass123!",
            first_name="Fresh",
            last_name="Member",
        )

        self.client.force_login(staff)
        response = self.client.get(reverse("staff_dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Registration Notification")
        self.assertContains(response, "freshmember@example.com")


class DistrictWorkflowTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.suva = District.objects.create(name='Suva', slug='suva')
        self.nadi = District.objects.create(name='Nadi', slug='nadi')
        self.staff = User.objects.create_user(username='districtstaff', password='StrongPass123!', role='district_staff', assigned_district=self.suva)
        self.member_user = User.objects.create_user(username='applicant', password='StrongPass123!', role='member')
        self.other_user = User.objects.create_user(username='other', password='StrongPass123!', role='member')
        self.member = Member.objects.create(
            user=self.member_user, first_name='Suva', last_name='Member', district=self.suva,
            category=MemberCategory.objects.create(name='Primary'),
        )
        self.other = Member.objects.create(user=self.other_user, first_name='Nadi', last_name='Member', district=self.nadi)
        self.client.force_login(self.staff)

    def test_dashboard_only_contains_assigned_district_members(self):
        response = self.client.get(reverse('staff_dashboard'))
        self.assertContains(response, 'Suva Member')
        self.assertContains(response, '<th>Category</th>', html=True)
        self.assertContains(response, '<td>Primary</td>', html=True)
        self.assertNotContains(response, 'Nadi Member')
        for file_format in ('xlsx', 'pdf'):
            own_url = reverse('district_members_export', args=[self.suva.pk, file_format])
            other_url = reverse('district_members_export', args=[self.nadi.pk, file_format])
            self.assertContains(response, f'href="{own_url}"')
            self.assertNotContains(response, f'href="{other_url}"')

    def test_district_staff_can_download_only_their_district(self):
        excel_url = reverse('district_members_export', args=[self.suva.pk, 'xlsx'])
        response = self.client.get(excel_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Disposition'], 'attachment; filename="suva-members.xlsx"')
        with ZipFile(BytesIO(b''.join(response.streaming_content))) as workbook:
            member_data = workbook.read('xl/sharedStrings.xml')
        self.assertIn(b'Suva Member', member_data)
        self.assertIn(b'Category', member_data)
        self.assertIn(b'Primary', member_data)
        self.assertNotIn(b'Nadi Member', member_data)

        pdf_url = reverse('district_members_export', args=[self.suva.pk, 'pdf'])
        response = self.client.get(pdf_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertEqual(response['Content-Disposition'], 'attachment; filename="suva-members.pdf"')
        self.assertTrue(b''.join(response.streaming_content).startswith(b'%PDF-'))

        for file_format in ('xlsx', 'pdf'):
            other_url = reverse('district_members_export', args=[self.nadi.pk, file_format])
            self.assertEqual(self.client.get(other_url).status_code, 403)

    def test_staff_cannot_approve_another_district(self):
        response = self.client.post(reverse('approve_member', args=[self.other.pk]))
        self.assertEqual(response.status_code, 403)
        self.other.refresh_from_db()
        self.assertEqual(self.other.membership_status, 'pending')

    def test_approval_is_atomic_and_audited(self):
        response = self.client.post(reverse('approve_member', args=[self.member.pk]), {'comment': 'Verified'})
        self.assertRedirects(response, reverse('staff_dashboard'))
        audit = MembershipApprovalAudit.objects.get(application=self.member)
        self.assertEqual((audit.action, audit.acting_user, audit.staff_district), ('approved', self.staff, self.suva))

    def test_unassigned_staff_sees_no_members(self):
        self.staff.assigned_district = None
        self.staff.save(update_fields=['assigned_district'])
        response = self.client.get(reverse('staff_dashboard'))
        self.assertContains(response, 'has not been assigned to a district')
        self.assertNotContains(response, 'Suva Member')


class RegistrationDistrictTests(TestCase):
    def test_district_is_required_and_inactive_is_rejected(self):
        inactive = District.objects.create(name='Closed', slug='closed', is_active=False)
        form = MemberRegistrationForm(data={'district': inactive.pk})
        self.assertFalse(form.is_valid())
        self.assertIn('district', form.errors)


class MemberProfileUpdateTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(
            username='profilemember',
            email='old@example.com',
            password='StrongPass123!',
            first_name='Old',
            last_name='Name',
            role='member',
        )
        self.district = District.objects.create(name='Suva', slug='profile-suva')
        self.category = MemberCategory.objects.create(name='Primary')
        self.member = Member.objects.create(
            user=self.user,
            first_name='Old',
            last_name='Name',
            dob=date(1980, 1, 1),
            tpf_number='TPF-100',
            ftra_register_num='FTRA-100',
            email='old@example.com',
            phone_number='123456',
            residing_address='Old address',
            category=self.category,
            district=self.district,
            school='Old school',
            position='Head Teacher',
            start_year=2010,
            membership_status='active',
        )
        self.client.force_login(self.user)

    def test_member_can_update_registration_and_account_details(self):
        response = self.client.post(
            reverse('update_member_profile'),
            {
                'first_name': 'Updated',
                'last_name': 'Member',
                'dob': '1981-02-03',
                'tpf_number': 'TPF-101',
                'ftra_register_num': 'FTRA-101',
                'phone_number': '987654',
                'residing_address': 'New address',
                'category': self.category.pk,
                'district': self.district.pk,
                'school': 'New school',
                'position': 'Acting Head Teacher',
                'start_year': 2012,
                'username': 'profilememberupdated',
                'email': 'updated@example.com',
            },
        )

        self.assertRedirects(response, reverse('profile'))
        self.member.refresh_from_db()
        self.user.refresh_from_db()
        self.assertEqual(self.member.school, 'New school')
        self.assertEqual(self.member.dob, date(1981, 2, 3))
        self.assertEqual(self.member.tpf_number, 'TPF-101')
        self.assertEqual(self.member.ftra_register_num, 'FTRA-101')
        self.assertEqual(self.member.phone_number, '987654')
        self.assertEqual(self.member.residing_address, 'New address')
        self.assertEqual(self.member.category, self.category)
        self.assertEqual(self.member.district, self.district)
        self.assertEqual(self.member.position, 'Acting Head Teacher')
        self.assertEqual(self.member.start_year, 2012)
        self.assertEqual(self.member.email, 'updated@example.com')
        self.assertEqual(self.user.username, 'profilememberupdated')
        self.assertEqual(self.user.email, 'updated@example.com')
        self.assertEqual((self.user.first_name, self.user.last_name), ('Updated', 'Member'))
        self.assertEqual(self.user.phone_number, '987654')

    def test_member_can_open_profile_update_form(self):
        response = self.client.get(reverse('update_member_profile'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'accounts/register.html')
        self.assertContains(response, 'Update My Profile')
        self.assertContains(response, 'name="username"')
        self.assertContains(response, 'name="email"')
        self.assertContains(response, 'name="first_name"')
        self.assertContains(response, 'name="last_name"')
        self.assertContains(response, 'name="dob"')
        self.assertContains(response, 'name="tpf_number"')
        self.assertContains(response, 'name="ftra_register_num"')
        self.assertContains(response, 'name="phone_number"')
        self.assertContains(response, 'name="residing_address"')
        self.assertContains(response, 'name="category"')
        self.assertContains(response, 'name="district"')
        self.assertContains(response, 'name="school"')
        self.assertContains(response, 'name="position"')
        self.assertContains(response, 'name="start_year"')
        self.assertContains(response, 'name="profile_photo"')
        self.assertContains(response, 'name="id_document"')

    def test_pending_member_can_open_profile_update_form(self):
        self.member.membership_status = 'pending'
        self.member.save(update_fields=['membership_status'])
        response = self.client.get(reverse('update_member_profile'))
        self.assertEqual(response.status_code, 200)

    def test_member_dashboard_shows_profile_update_link(self):
        response = self.client.get(reverse('member_dashboard'))
        self.assertContains(response, reverse('update_member_profile'))
        self.assertContains(response, 'Update My Profile')

    def test_staff_can_update_own_account_profile(self):
        self.member.delete()
        self.user.role = 'staff'
        self.user.save(update_fields=['role'])
        response = self.client.get(reverse('update_member_profile'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'accounts/register.html')
        self.assertContains(response, 'name="date_of_birth"')
        self.assertNotContains(response, 'name="tpf_number"')
        self.assertNotContains(response, 'name="school"')
        self.assertContains(response, 'Professional Information')
        self.assertContains(response, 'name="department"')

        response = self.client.post(
            reverse('update_member_profile'),
            {
                'first_name': 'Staff',
                'last_name': 'Updated',
                'username': 'staffupdated',
                'email': 'staff-updated@example.com',
                'phone_number': '555123',
                'date_of_birth': '1975-04-02',
                'department': 'Education',
                'position': 'Coordinator',
            },
        )
        self.assertRedirects(response, reverse('staff_dashboard'))
        self.user.refresh_from_db()
        self.assertEqual(self.user.username, 'staffupdated')
        self.assertEqual(self.user.email, 'staff-updated@example.com')
        self.assertEqual((self.user.first_name, self.user.last_name), ('Staff', 'Updated'))
        self.assertEqual(self.user.phone_number, '555123')
        self.assertEqual(self.user.department, 'Education')
        self.assertEqual(self.user.position, 'Coordinator')

        response = self.client.get(reverse('staff_dashboard'))
        self.assertContains(response, 'Update My Profile')

    def test_staff_with_member_record_can_update_registration_fields(self):
        self.user.role = 'staff'
        self.user.save(update_fields=['role'])

        response = self.client.get(reverse('update_member_profile'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="school"')
        self.assertContains(response, 'name="tpf_number"')

    def test_admin_without_member_record_can_submit_registration_profile(self):
        self.member.delete()
        self.user.role = 'admin'
        self.user.save(update_fields=['role'])

        response = self.client.get(reverse('update_member_profile'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="school"')
        self.assertFalse(Member.objects.filter(user=self.user).exists())

        response = self.client.post(
            reverse('update_member_profile'),
            {
                'username': 'adminmember',
                'email': 'adminmember@example.com',
                'first_name': 'Admin',
                'last_name': 'Member',
                'dob': '1982-03-04',
                'tpf_number': 'TPF-ADMIN',
                'ftra_register_num': 'FTRA-ADMIN',
                'phone_number': '555987',
                'residing_address': 'Admin address',
                'category': self.category.pk,
                'district': self.district.pk,
                'school': 'Admin school',
                'position': 'Head Teacher',
                'start_year': 2015,
            },
        )

        self.assertRedirects(response, reverse('staff_dashboard'))
        member = Member.objects.get(user=self.user)
        self.user.refresh_from_db()
        self.assertEqual(member.membership_status, 'pending')
        self.assertEqual(member.school, 'Admin school')
        self.assertEqual(member.tpf_number, 'TPF-ADMIN')
        self.assertEqual(self.user.first_name, 'Admin')
        self.assertEqual(self.user.email, 'adminmember@example.com')


class MemberPresenceTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.member_user = User.objects.create_user(
            username='online-member',
            email='online@example.com',
            password='StrongPass123!',
            role='member',
        )
        self.district = District.objects.create(name='Presence District', slug='presence')
        self.member = Member.objects.create(
            user=self.member_user,
            first_name='Online',
            last_name='Member',
            district=self.district,
            school='Presence School',
            membership_status='active',
        )

    def test_member_request_records_online_duration_and_resets_after_idle_timeout(self):
        now = timezone.now()
        previous_online_since = now - timedelta(minutes=30)
        self.member_user.last_activity = now - timedelta(minutes=6)
        self.member_user.online_since = previous_online_since
        self.member_user.save(update_fields=['last_activity', 'online_since'])
        self.client.force_login(self.member_user)

        response = self.client.get(reverse('profile'))

        self.assertEqual(response.status_code, 200)
        self.member_user.refresh_from_db()
        self.assertEqual(self.member_user.last_activity, self.member_user.online_since)
        self.assertGreater(self.member_user.online_since, previous_online_since)

    def test_staff_dashboard_lists_only_recently_active_approved_members(self):
        User = get_user_model()
        now = timezone.now()
        self.member_user.online_since = now - timedelta(minutes=12)
        self.member_user.last_activity = now - timedelta(minutes=1)
        self.member_user.save(update_fields=['online_since', 'last_activity'])

        stale_user = User.objects.create_user(
            username='offline-member',
            password='StrongPass123!',
            role='member',
            last_activity=now - timedelta(minutes=6),
            online_since=now - timedelta(minutes=15),
        )
        Member.objects.create(
            user=stale_user,
            first_name='Offline',
            last_name='Member',
            district=self.district,
            membership_status='active',
        )

        pending_user = User.objects.create_user(
            username='pending-member',
            password='StrongPass123!',
            role='member',
            last_activity=now - timedelta(minutes=1),
            online_since=now - timedelta(minutes=3),
        )
        Member.objects.create(
            user=pending_user,
            first_name='Pending',
            last_name='Member',
            district=self.district,
            membership_status='pending',
        )
        staff = User.objects.create_user(
            username='presence-staff',
            password='StrongPass123!',
            role='staff',
        )
        self.client.force_login(staff)

        response = self.client.get(reverse('staff_dashboard'))

        self.assertEqual(response.context['online_members_count'], 1)
        self.assertEqual(response.context['online_members'][0], self.member)
        self.assertContains(response, 'Members Online')
        self.assertContains(response, 'Online Member')
        self.assertContains(response, 'online-members-table')
        self.assertContains(response, 'pending-members-table')
        self.assertContains(response, 'district-table-1')
        self.assertContains(response, 'data-datatable="false"')
        self.assertContains(response, 'aria-label="Export Presence District members"')
        self.assertContains(response, 'Export Excel')
        self.assertContains(response, 'Export PDF')
        self.assertContains(response, 'buttons/3.2.6/js/buttons.html5.min.js')
        self.assertContains(response, 'jszip.min.js')
        self.assertContains(response, 'pdfmake.min.js')
        rendered_html = response.content.decode()
        self.assertLess(
            rendered_html.index('https://code.jquery.com/jquery-3.7.1.min.js'),
            rendered_html.index('https://cdn.datatables.net/2.3.8/js/dataTables.min.js'),
        )
        self.assertEqual(
            [member.full_name for member in response.context['online_members']],
            ['Online Member'],
        )

    def test_member_heartbeat_refreshes_presence(self):
        self.client.force_login(self.member_user)

        response = self.client.post(reverse('member_presence_heartbeat'))

        self.assertEqual(response.status_code, 200)
        self.member_user.refresh_from_db()
        self.assertIsNotNone(self.member_user.last_activity)
        self.assertIsNotNone(self.member_user.online_since)


class RepresentativeAndPasswordTests(TestCase):
    def test_only_active_representatives_appear(self):
        district = District.objects.create(name='Suva', slug='suva')
        DistrictRepresentative.objects.create(district=district, name='Active Rep', phone='123', email='rep@example.com')
        DistrictRepresentative.objects.create(district=district, name='Hidden Rep', is_active=False)
        response = self.client.get(reverse('home'))
        self.assertContains(response, 'Active Rep')
        self.assertNotContains(response, 'Hidden Rep')
        self.assertNotContains(response, 'leaflet', html=False)

    def test_password_change_keeps_user_logged_in(self):
        user = get_user_model().objects.create_user(username='member', password='OldStrong123!', role='member')
        self.client.force_login(user)
        response = self.client.post(reverse('password_change'), {'old_password': 'OldStrong123!', 'new_password1': 'NewStrong456!', 'new_password2': 'NewStrong456!'})
        self.assertRedirects(response, reverse('password_change_done'))
        self.assertIn('_auth_user_id', self.client.session)


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class PasswordResetTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="resetmember",
            email="resetmember@example.com",
            password="OldStrong123!",
            role="member",
        )

    def test_login_displays_password_reset_link(self):
        response = self.client.get(reverse("login"))
        self.assertContains(response, reverse("password_reset"))

    def test_registered_email_can_reset_password_from_email_link(self):
        response = self.client.post(
            reverse("password_reset"),
            {"email": self.user.email},
        )
        self.assertRedirects(response, reverse("password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.user.email])

        reset_url = next(
            line for line in mail.outbox[0].body.splitlines() if line.startswith("http")
        )
        reset_path = urlsplit(reset_url).path
        response = self.client.get(reset_path, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="new_password1"')
        confirm_path = response.wsgi_request.path

        response = self.client.post(
            confirm_path,
            {
                "new_password1": "NewStrong456!",
                "new_password2": "NewStrong456!",
            },
        )
        self.assertRedirects(response, reverse("password_reset_complete"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("NewStrong456!"))
        self.assertFalse(self.user.check_password("OldStrong123!"))

    def test_unregistered_email_receives_generic_confirmation_without_email(self):
        response = self.client.post(
            reverse("password_reset"),
            {"email": "unknown@example.com"},
        )
        self.assertRedirects(response, reverse("password_reset_done"))
        self.assertEqual(mail.outbox, [])
