"""Passwordless sign-in: a six-digit code is emailed and exchanged for API tokens."""
import hashlib
import hmac
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import User
from django.db import transaction
from django.utils import timezone

from . import emails
from .models import CustomerProfile, LoginCode, Order

MAX_ATTEMPTS = 5
RESEND_AFTER = timedelta(seconds=45)
MAX_PER_HOUR = 5


class CodeError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def _hash(email, code):
    return hmac.new(settings.SECRET_KEY.encode(), f"{email}:{code}".encode(), hashlib.sha256).hexdigest()


def issue(email):
    email = email.strip().lower()
    now = timezone.now()
    recent = LoginCode.objects.filter(email=email, created_at__gte=now - timedelta(hours=1))
    latest = recent.first()
    if latest and now - latest.created_at < RESEND_AFTER:
        raise CodeError("Please wait a few seconds before requesting another code.", 429)
    if recent.count() >= MAX_PER_HOUR:
        raise CodeError("Too many codes requested. Please try again in an hour.", 429)
    code = f"{secrets.randbelow(1_000_000):06d}"
    LoginCode.objects.filter(email=email, used=False).update(used=True)  # only the newest code works
    LoginCode.objects.create(email=email, code_hash=_hash(email, code),
                             expires_at=now + timedelta(minutes=settings.LOGIN_CODE_MINUTES))
    emails.login_code(email, code)
    return code


def verify(email, code):
    """Return (user, created) for a valid code, or raise CodeError."""
    email = email.strip().lower()
    code = "".join(ch for ch in str(code) if ch.isdigit())
    error = None
    with transaction.atomic():  # errors are raised after commit so the attempt count is kept
        entry = (LoginCode.objects.select_for_update()
                 .filter(email=email, used=False, expires_at__gt=timezone.now()).first())
        if not entry:
            error = "This code has expired. Request a new one."
        else:
            entry.attempts += 1
            if hmac.compare_digest(entry.code_hash, _hash(email, code)):
                entry.used = True
            else:
                if entry.attempts >= MAX_ATTEMPTS:
                    entry.used = True
                error = "That code isn't right. Request a new one." if entry.used else "That code isn't right. Check it and try again."
            entry.save(update_fields=["attempts", "used"])
    if error:
        raise CodeError(error)

    user = User.objects.filter(email__iexact=email).order_by("id").first()
    created = user is None
    if created:
        user = User(username=email[:150], email=email)
        user.set_unusable_password()
        user.save()
    CustomerProfile.objects.get_or_create(user=user)
    # Orders placed as a guest with this (now verified) email become part of the account.
    Order.objects.filter(email__iexact=email, user__isnull=True).update(user=user)
    return user, created
