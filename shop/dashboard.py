"""Admin home page numbers and sidebar badges."""
from django.conf import settings
from django.db.models import Sum
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html

from .models import ContactMessage, Enquiry, Order, Product, Subscriber


def environment(request):
    return ["Local", "warning"] if settings.DEBUG else ["Live", "success"]


def badge_new_orders(request):
    return Order.objects.filter(status="pending").count() or None


def badge_new_enquiries(request):
    return Enquiry.objects.filter(status="new").count() or None


def badge_unreplied(request):
    return ContactMessage.objects.filter(handled=False).count() or None


def _n(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


def _money(v):
    return f"GH₵{(v or 0):,.2f}"


def dashboard(request, context):
    now = timezone.localtime()
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    orders = Order.objects.all()
    order_url = reverse("admin:shop_order_changelist")
    product_url = reverse("admin:shop_product_changelist")

    kpis = [
        ("New orders", orders.filter(status="pending").count(), "To confirm with the customer", f"{order_url}?status__exact=pending"),
        ("Car enquiries", Enquiry.objects.filter(status="new").count(), "New — call to arrange a viewing",
         reverse("admin:shop_enquiry_changelist") + "?status__exact=new"),
        ("Paid this month", _money(orders.filter(payment_status="paid", paid_at__gte=month_start).aggregate(s=Sum("total"))["s"]),
         f"{orders.filter(payment_status='paid', paid_at__gte=month_start).count()} paid orders", f"{order_url}?payment_status__exact=paid"),
        ("In progress", orders.filter(status__in=["paid", "shipped"]).count(), "Paid or out for delivery", f"{order_url}?status__in=paid,shipped"),
        ("Orders this month", orders.filter(created_at__gte=month_start).count(),
         _money(orders.filter(created_at__gte=month_start).exclude(status="cancelled").aggregate(s=Sum("total"))["s"]) + " ordered",
         order_url),
        ("Unreplied messages", ContactMessage.objects.filter(handled=False).count(), "From the contact page",
         reverse("admin:shop_contactmessage_changelist") + "?handled__exact=0"),
        ("Products live", Product.objects.filter(is_active=True).count(),
         f"{Product.objects.filter(is_active=True, stock=0).count()} out of stock · {_n(Subscriber.objects.count(), 'subscriber')}",
         product_url + "?is_active__exact=1"),
    ]

    latest = orders.prefetch_related("items")[:8]
    latest_table = {
        "headers": ["Reference", "Customer", "Phone", "Items", "Total", "Payment", "Status", "Received"],
        "rows": [[
            format_html('<a class="font-semibold text-primary-600" href="{}">{}</a>', reverse("admin:shop_order_change", args=[o.pk]), o.reference),
            o.customer_name, o.phone, sum(i.quantity for i in o.items.all()), _money(o.total), o.get_payment_status_display(),
            o.get_status_display(),
            timezone.localtime(o.created_at).strftime("%d %b, %H:%M"),
        ] for o in latest],
    }

    low = Product.objects.filter(is_active=True, stock__lte=2).select_related("brand").order_by("stock", "name")[:8]
    stock_table = {
        "headers": ["Product", "Brand", "Stock"],
        "rows": [[
            format_html('<a href="{}">{}</a>', reverse("admin:shop_product_change", args=[p.pk]), p.name),
            p.brand.name if p.brand else "—", "Out of stock" if p.stock == 0 else p.stock,
        ] for p in low],
    }

    no_photo = Product.objects.filter(is_active=True, images__isnull=True).count()

    context.update({
        "kpis": kpis,
        "latest_table": latest_table,
        "stock_table": stock_table,
        "no_photo": no_photo,
        "no_photo_url": product_url + "?has_photo=no",
        "order_url": order_url,
        "storefront_url": settings.FRONTEND_URL,
        "greeting": request.user.first_name or request.user.get_username(),
    })
    return context
