"""Transactional emails. Sent through Resend's SMTP relay when RESEND_API_KEY is set (see settings)."""
import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string

log = logging.getLogger(__name__)


def send(to, subject, template, context):
    context = {"store": settings.STORE_NAME, "site": settings.FRONTEND_URL, **context}
    html = render_to_string(f"emails/{template}.html", context)
    text = render_to_string(f"emails/{template}.txt", context)
    msg = EmailMultiAlternatives(subject, text, settings.DEFAULT_FROM_EMAIL, [to] if isinstance(to, str) else to)
    msg.attach_alternative(html, "text/html")
    try:
        msg.send()
        return True
    except Exception:  # never let an email outage break checkout or sign-in
        log.exception("Email to %s failed: %s", to, subject)
        return False


def notify_staff(subject, template, context):
    if settings.STORE_NOTIFY_EMAIL:
        send(settings.STORE_NOTIFY_EMAIL, subject, template, context)


def login_code(email, code):
    return send(email, f"{code} is your {settings.STORE_NAME} sign-in code", "login_code", {"code": code, "minutes": settings.LOGIN_CODE_MINUTES})


def order_received(order):
    send(order.email, f"We've received your order {order.reference}", "order_received", {"order": order, "items": order.items.all()})
    notify_staff(f"New order {order.reference}", "staff_order", {"order": order, "items": order.items.all()})


def order_paid(order):
    send(order.email, f"Payment confirmed for {order.reference}", "order_paid", {"order": order, "items": order.items.all()})
    notify_staff(f"Paid: {order.reference}", "staff_order", {"order": order, "items": order.items.all()})


def enquiry_received(enquiry):
    send(enquiry.email, f"Your enquiry about the {enquiry.product_name}", "enquiry_received", {"enquiry": enquiry})
    notify_staff(f"New car enquiry: {enquiry.product_name}", "staff_enquiry", {"enquiry": enquiry})
