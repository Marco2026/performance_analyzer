from __future__ import annotations

from uuid import uuid4


class GuestSessionMiddleware:
    """Ensure anonymous users always have a stable guest session key.

    Session cookie is configured to expire when the browser closes.
    """

    SESSION_KEY = "guest_session_key"

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not request.user.is_authenticated:
            guest_key = request.session.get(self.SESSION_KEY)
            if not guest_key:
                guest_key = uuid4().hex
                request.session[self.SESSION_KEY] = guest_key
            request.session.set_expiry(0)
            request.guest_session_key = guest_key
        else:
            request.guest_session_key = request.session.get(self.SESSION_KEY, "")
        return self.get_response(request)
