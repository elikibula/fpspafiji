from django.urls import path
from accounts.dashboard_api import members_trend, tickets_trend

from . import views
from .district_exports import district_members_export

urlpatterns = [
    path('register/', views.register, name='register'),
    path('login/', views.custom_login, name='login'),
    path('logout/', views.custom_logout, name='logout'),
    path('profile/', views.profile, name='profile'),
    path('update-profile/', views.update_member_profile, name='update_member_profile'),
    path('complete-profile/', views.registration_entry, name='complete_member_profile'),
    path('pending-approval/', views.pending_approval, name='pending_approval'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('staff-dashboard/', views.staff_dashboard, name='staff_dashboard'),
    path(
        'staff-dashboard/district/<int:district_id>/members/<str:file_format>/',
        district_members_export,
        name='district_members_export',
    ),
    path('member-dashboard/', views.member_dashboard, name='member_dashboard'),
    path('member-presence/heartbeat/', views.member_presence_heartbeat, name='member_presence_heartbeat'),
    path('api/dashboard/members-trend/', members_trend, name='api_members_trend'),
    path('api/dashboard/tickets-trend/', tickets_trend, name='api_tickets_trend'),
    path('api/inprogress/trend/', views.inprogress_trend, name='api_inprogress_trend'),
    path('staff-dashboard/approve-member/<int:member_id>/', views.approve_member, name='approve_member'),
    path('staff-dashboard/reject-member/<int:member_id>/', views.reject_member, name='reject_member'),
    path('staff-dashboard/return-member/<int:member_id>/', views.return_member, name='return_member'),
    path('account/password/change/', views.CustomPasswordChangeView.as_view(), name='password_change'),
    path('account/password/change/done/', views.CustomPasswordChangeDoneView.as_view(), name='password_change_done'),
    path('password-reset/', views.CustomPasswordResetView.as_view(), name='password_reset'),
    path('password-reset/done/', views.CustomPasswordResetDoneView.as_view(), name='password_reset_done'),
    path(
        'password-reset/<uidb64>/<token>/',
        views.CustomPasswordResetConfirmView.as_view(),
        name='password_reset_confirm',
    ),
    path('password-reset/complete/', views.CustomPasswordResetCompleteView.as_view(), name='password_reset_complete'),
    
]
