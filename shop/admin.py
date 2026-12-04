import csv

from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import Group as AuthGroup
from django.contrib.auth.models import User
from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from unfold.admin import ModelAdmin, TabularInline
from unfold.decorators import display
from unfold.forms import AdminPasswordChangeForm, UserChangeForm, UserCreationForm

from . import emails
from .models import (Article, Banner, Brand, Category, ContactMessage, Customer, CustomerProfile, Enquiry, Group, Order,
                     OrderItem, Product, ProductImage, Subscriber)


def thumb(file, w=44, h=44, fit="cover"):
    if not file:
        return mark_safe('<span style="color:#a1a1aa">—</span>')
    return format_html('<img src="{}" style="width:{}px;height:{}px;object-fit:{};border-radius:6px;background:#f4f4f5" alt="">',
                       file.url, w, h, fit)


# ---------------------------------------------------------------- staff accounts
# Django's permission "groups" aren't used by this shop — hide them to keep the admin focused.
admin.site.unregister(AuthGroup)
admin.site.unregister(User)


@admin.register(User)
class StaffAdmin(BaseUserAdmin, ModelAdmin):
    form = UserChangeForm
    add_form = UserCreationForm
    change_password_form = AdminPasswordChangeForm
    list_display = ("username", "first_name", "email", "is_superuser", "is_active", "last_login")
    list_filter = ("is_superuser", "is_active")
    fieldsets = (
        (None, {"fields": ("username", "password")}),
        ("Details", {"fields": ("first_name", "last_name", "email")}),
        ("Access", {"fields": ("is_active", "is_staff", "is_superuser", "user_permissions"),
                    "description": "Owners (superusers) can do everything. For other staff, tick 'Staff status' and choose what they can manage."}),
    )
    filter_horizontal = ("user_permissions",)

    def get_queryset(self, request):
        return super().get_queryset(request).filter(is_staff=True)



class ProfileInline(admin.StackedInline):
    model = CustomerProfile
    can_delete = False
    fields = ("phone", "address", "city")
    verbose_name_plural = "Contact details"


@admin.register(Customer)
class CustomerAdmin(ModelAdmin):
    list_display = ("email", "first_name", "phone", "orders_count", "date_joined", "last_login", "is_active")
    list_filter = ("is_active", "date_joined")
    search_fields = ("email", "first_name", "profile__phone")
    fields = ("email", "first_name", "is_active", "date_joined", "last_login")
    readonly_fields = ("email", "date_joined", "last_login")
    inlines = [ProfileInline]

    def get_queryset(self, request):
        return super().get_queryset(request).filter(is_staff=False).select_related("profile").annotate(n=Count("orders"))

    def has_add_permission(self, request):
        return False  # customers create their own accounts by signing in with an email code

    @display(description="Phone")
    def phone(self, obj):
        return getattr(getattr(obj, "profile", None), "phone", "") or "—"

    @display(description="Orders", ordering="n")
    def orders_count(self, obj):
        return obj.n


# ---------------------------------------------------------------- catalogue
class HasPhotoFilter(admin.SimpleListFilter):
    title = "photo"
    parameter_name = "has_photo"

    def lookups(self, request, model_admin):
        return [("yes", "Has photo"), ("no", "No photo yet")]

    def queryset(self, request, qs):
        if self.value() == "yes":
            return qs.filter(images__isnull=False).distinct()
        if self.value() == "no":
            return qs.filter(images__isnull=True)
        return qs


class StockFilter(admin.SimpleListFilter):
    title = "stock"
    parameter_name = "stock_state"

    def lookups(self, request, model_admin):
        return [("out", "Out of stock"), ("low", "2 or fewer"), ("ok", "In stock")]

    def queryset(self, request, qs):
        return {"out": qs.filter(stock=0), "low": qs.filter(stock__gt=0, stock__lte=2), "ok": qs.filter(stock__gt=2)}.get(self.value(), qs)


class ProductImageInline(TabularInline):
    model = ProductImage
    extra = 1
    fields = ("preview", "image", "order")
    readonly_fields = ("preview",)
    verbose_name_plural = "Photos"

    @display(description="Preview")
    def preview(self, obj):
        return thumb(obj.image, 64, 64)


@admin.register(Product)
class ProductAdmin(ModelAdmin):
    list_display = ("photo", "name", "brand", "category", "price", "stock", "is_active", "is_featured")
    list_display_links = ("photo", "name")
    list_editable = ("price", "stock", "is_active", "is_featured")
    list_filter = ("category", "brand", "is_active", "is_featured", StockFilter, HasPhotoFilter)
    search_fields = ("name", "description", "brand__name")
    list_select_related = ("brand", "category")
    autocomplete_fields = ("category", "brand")
    inlines = [ProductImageInline]
    list_per_page = 30
    actions = ["show_on_site", "hide_from_site"]
    fieldsets = (
        (None, {"fields": ("name", ("brand", "category"), ("price", "stock"))}),
        ("Details shown on the product page", {"fields": ("description", "specs", "warranty")}),
        ("Visibility", {"fields": (("is_active", "is_featured"),)}),
        ("Web address", {"fields": ("slug",), "classes": ["collapse"],
                         "description": "Filled in automatically from the name. Only change it if you know why."}),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("images")

    @display(description="")
    def photo(self, obj):
        first = obj.images.all()[:1]
        return thumb(first[0].image if first else None)

    @admin.action(description="Show selected on the website")
    def show_on_site(self, request, qs):
        self.message_user(request, f"{qs.update(is_active=True)} product(s) now visible.")

    @admin.action(description="Hide selected from the website")
    def hide_from_site(self, request, qs):
        self.message_user(request, f"{qs.update(is_active=False)} product(s) hidden.")


@admin.register(Category)
class CategoryAdmin(ModelAdmin):
    list_display = ("picture", "name", "group", "products", "order")
    list_display_links = ("picture", "name")
    list_editable = ("order",)
    search_fields = ("name",)
    list_filter = ("group", "sale_mode")
    fields = ("name", "group", "sale_mode", "image", "icon", "order", "slug")
    readonly_fields = ("slug",)

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("group").annotate(n=Count("products"))

    @display(description="")
    def picture(self, obj):
        return thumb(obj.image)

    @display(description="Products", ordering="n")
    def products(self, obj):
        return obj.n


@admin.register(Group)
class GroupAdmin(ModelAdmin):
    list_display = ("name", "categories_list", "order")
    list_editable = ("order",)
    fields = ("name", "order", "slug")
    readonly_fields = ("slug",)

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("categories")

    @display(description="Categories")
    def categories_list(self, obj):
        return ", ".join(c.name for c in obj.categories.all()) or "—"


@admin.register(Brand)
class BrandAdmin(ModelAdmin):
    list_display = ("logo_preview", "name", "products", "featured")
    list_display_links = ("logo_preview", "name")
    list_editable = ("featured",)
    search_fields = ("name",)
    fields = ("name", "logo", "featured", "slug")
    readonly_fields = ("slug",)

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(n=Count("products", filter=Q(products__is_active=True)))

    @display(description="Logo")
    def logo_preview(self, obj):
        if not obj.logo:
            return "—"
        return format_html('<img src="{}" style="height:26px;max-width:110px;object-fit:contain" alt="">', obj.logo.url)

    @display(description="Products on site", ordering="n")
    def products(self, obj):
        return obj.n


# ---------------------------------------------------------------- website content
@admin.register(Banner)
class BannerAdmin(ModelAdmin):
    list_display = ("preview", "title", "link", "order", "is_active")
    list_display_links = ("preview", "title")
    list_editable = ("order", "is_active")
    fields = ("image", "eyebrow", "title", "subtitle", ("button_text", "link"), "align", ("order", "is_active"))

    @display(description="")
    def preview(self, obj):
        return thumb(obj.image, 96, 54)


@admin.register(Article)
class ArticleAdmin(ModelAdmin):
    list_display = ("preview", "title", "tag", "published", "created_at")
    list_display_links = ("preview", "title")
    list_editable = ("published",)
    search_fields = ("title", "body")
    fields = ("title", "tag", "image", "excerpt", "body", "published", "slug")
    readonly_fields = ("slug",)

    @display(description="")
    def preview(self, obj):
        return thumb(obj.image, 64, 44)


# ---------------------------------------------------------------- sales
class OrderItemInline(TabularInline):
    model = OrderItem
    extra = 0
    fields = ("name", "price", "quantity", "line")
    readonly_fields = fields
    can_delete = False
    verbose_name_plural = "Items requested"

    def has_add_permission(self, request, obj=None):
        return False

    @display(description="Unit price")
    def price(self, obj):
        return f"GH₵{obj.unit_price:,.2f}"

    @display(description="Line total")
    def line(self, obj):
        return f"GH₵{obj.line_total:,.2f}"


PAYMENT_LABELS = {"Not paid": "warning", "Paid": "success", "Refunded": "info"}

STATUS_LABELS = {
    "New order": "warning", "Confirmed with customer": "info", "Paid": "primary",
    "Shipped": "primary", "Delivered": "success", "Cancelled": "danger",
}


@admin.register(Order)
class OrderAdmin(ModelAdmin):
    list_display = ("reference", "customer_name", "phone", "city", "items_count", "total_display", "status_label",
                    "payment_label", "payment_method", "created_at")
    list_filter = ("status", "payment_status", "payment_method", "created_at")
    search_fields = ("reference", "customer_name", "email", "phone")
    date_hierarchy = "created_at"
    inlines = [OrderItemInline]
    readonly_fields = ("reference", "estimated_total", "created_at", "notes", "user", "payment_status", "paid_at")
    actions = ["mark_confirmed", "mark_paid", "mark_shipped", "mark_delivered", "mark_cancelled"]
    fieldsets = (
        ("Request", {"fields": (("reference", "created_at"), "estimated_total", "notes")}),
        ("Customer", {"fields": ("customer_name", ("email", "phone"), "address", "city")}),
        ("Customer account", {"fields": ("user",)}),
        ("Payment", {"fields": (("payment_method", "payment_status", "paid_at"),),
                     "description": "Agree payment with the customer, choose how they paid, then use the 'Mark as paid' action."}),
        ("Handling", {"fields": ("status", "staff_notes")}),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(n=Sum("items__quantity"))

    def has_add_permission(self, request):
        return False  # orders only come in from the website

    @display(description="Estimated total")
    def estimated_total(self, obj):
        return f"GH₵{obj.total:,.2f} — calculated from catalogue prices"

    @display(description="Items", ordering="n")
    def items_count(self, obj):
        return obj.n or 0

    @display(description="Estimated total", ordering="total")
    def total_display(self, obj):
        return f"GH₵{obj.total:,.2f}"

    @display(description="Payment", ordering="payment_status", label=PAYMENT_LABELS)
    def payment_label(self, obj):
        return obj.get_payment_status_display()

    @display(description="Status", ordering="status", label=STATUS_LABELS)
    def status_label(self, obj):
        return obj.get_status_display()

    def _set(self, request, qs, status):
        n = qs.update(status=status)
        self.message_user(request, f"{n} order(s) marked as {dict(Order.STATUS)[status].lower()}.", messages.SUCCESS)

    @admin.action(description="Mark as confirmed with customer")
    def mark_confirmed(self, request, qs):
        self._set(request, qs, "confirmed")

    @admin.action(description="Mark as paid (takes items out of stock and emails the customer)")
    def mark_paid(self, request, qs):
        n = 0
        for order in qs:
            if order.mark_paid():
                emails.order_paid(order)
                n += 1
        self.message_user(request, f"{n} order(s) marked as paid.", messages.SUCCESS)

    @admin.action(description="Mark as shipped")
    def mark_shipped(self, request, qs):
        self._set(request, qs, "shipped")

    @admin.action(description="Mark as delivered")
    def mark_delivered(self, request, qs):
        self._set(request, qs, "delivered")

    @admin.action(description="Mark as cancelled")
    def mark_cancelled(self, request, qs):
        self._set(request, qs, "cancelled")


ENQUIRY_LABELS = {"New": "warning", "Contacted": "info", "Viewing booked": "primary", "Sold": "success", "Closed": ""}


@admin.register(Enquiry)
class EnquiryAdmin(ModelAdmin):
    list_display = ("product_name", "name", "phone", "preferred_date", "status_label", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("product_name", "name", "email", "phone")
    readonly_fields = ("product", "product_name", "user", "name", "email", "phone", "preferred_date", "message", "created_at")
    fieldsets = (
        ("Enquiry", {"fields": ("product", ("name", "phone", "email"), ("preferred_date", "created_at"), "message")}),
        ("Handling", {"fields": ("status", "staff_notes"), "description": "Cars are paid in person. Record the outcome here."}),
    )
    actions = ["mark_contacted", "mark_viewing", "mark_sold", "mark_closed"]

    def has_add_permission(self, request):
        return False

    @display(description="Status", ordering="status", label=ENQUIRY_LABELS)
    def status_label(self, obj):
        return obj.get_status_display()

    def _set(self, request, qs, value):
        self.message_user(request, f"{qs.update(status=value)} enquiry(ies) updated.", messages.SUCCESS)

    @admin.action(description="Mark as contacted")
    def mark_contacted(self, request, qs):
        self._set(request, qs, "contacted")

    @admin.action(description="Mark as viewing booked")
    def mark_viewing(self, request, qs):
        self._set(request, qs, "viewing")

    @admin.action(description="Mark as sold")
    def mark_sold(self, request, qs):
        self._set(request, qs, "sold")

    @admin.action(description="Mark as closed")
    def mark_closed(self, request, qs):
        self._set(request, qs, "closed")


@admin.register(ContactMessage)
class ContactMessageAdmin(ModelAdmin):
    list_display = ("email", "name", "phone", "short_message", "handled", "created_at")
    list_editable = ("handled",)
    list_filter = ("handled", "created_at")
    search_fields = ("email", "name", "message")
    fields = ("name", "email", "phone", "message", "created_at", "handled")
    readonly_fields = ("name", "email", "phone", "message", "created_at")
    actions = ["mark_replied"]

    def has_add_permission(self, request):
        return False

    @display(description="Message")
    def short_message(self, obj):
        return obj.message[:70] + ("…" if len(obj.message) > 70 else "")

    @admin.action(description="Mark as replied")
    def mark_replied(self, request, qs):
        self.message_user(request, f"{qs.update(handled=True)} message(s) marked as replied.")


@admin.register(Subscriber)
class SubscriberAdmin(ModelAdmin):
    list_display = ("email", "created_at")
    search_fields = ("email",)
    actions = ["export_csv"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    @admin.action(description="Download selected as CSV")
    def export_csv(self, request, qs):
        resp = HttpResponse(content_type="text/csv")
        resp["Content-Disposition"] = 'attachment; filename="eritbuy-subscribers.csv"'
        w = csv.writer(resp)
        w.writerow(["email", "joined"])
        for s in qs:
            w.writerow([s.email, s.created_at.date().isoformat()])
        return resp
