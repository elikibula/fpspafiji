from datetime import timedelta

from django.contrib.auth import get_user_model
from django.shortcuts import redirect
from django.db.utils import OperationalError, ProgrammingError
from django.utils import timezone

from membership.models import Member

MEMBER_ONLINE_TIMEOUT = timedelta(minutes=5)
PRESENCE_UPDATE_INTERVAL = timedelta(seconds=30)


class MemberPresenceMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user and user.is_authenticated and getattr(user, "role", None) == "member":
            now = timezone.now()
            last_activity = user.last_activity
            if (
                last_activity is None
                or now - last_activity >= PRESENCE_UPDATE_INTERVAL
            ):
                updates = {"last_activity": now}
                if (
                    last_activity is None
                    or now - last_activity > MEMBER_ONLINE_TIMEOUT
                ):
                    updates["online_since"] = now

                get_user_model()._default_manager.filter(pk=user.pk).update(**updates)
                user.last_activity = now
                if "online_since" in updates:
                    user.online_since = now

        return self.get_response(request)


class PendingMemberApprovalMiddleware:
    """Keep registered members out of authenticated content until staff approve them."""

    ALLOWED_PREFIXES = (
        "/accounts/complete-profile/",
        "/accounts/update-profile/",
        "/accounts/member-presence/heartbeat/",
        "/accounts/pending-approval/",
        "/accounts/logout/",
        "/accounts/login/",
        "/accounts/account/password/change/",
        "/static/",
        "/media/",
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user and user.is_authenticated and getattr(user, "role", None) == "member":
            path = request.path
            if not any(path.startswith(prefix) for prefix in self.ALLOWED_PREFIXES):
                try:
                    member = Member.objects.get(user=user)
                except Member.DoesNotExist:
                    return redirect("complete_member_profile")
                except (OperationalError, ProgrammingError):
                    return self.get_response(request)

                if member.membership_status != "active":
                    return redirect("pending_approval")

        return self.get_response(request)
