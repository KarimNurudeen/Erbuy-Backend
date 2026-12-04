from decimal import Decimal

from django.conf import settings
from django.contrib.auth.models import User
from django.db import models, transaction
from django.db.models import F
from django.utils import timezone
from django.utils.text import slugify


class Sluggable(models.Model):
    slug = models.SlugField(max_length=160, unique=True, blank=True)

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(getattr(self, "name", None) or getattr(self, "title", ""))
            slug, i = base, 1
            while type(self).objects.filter(slug=slug).exclude(pk=self.pk).exists():
                i += 1
                slug = f"{base}-{i}"
            self.slug = slug
        super().save(*args, **kwargs)


def storefront(path):
    return settings.FRONTEND_URL.rstrip("/") + path


class Group(Sluggable):
    """Top-level department (Laptops, Desktops, Phones, Cars, Accessories)."""
    name = models.CharField(max_length=80)
    order = models.PositiveIntegerField(default=0, help_text="Lower numbers show first")

    class Meta:
        ordering = ["order", "name"]
        verbose_name = "department"

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return storefront(f"/shop/{self.slug}")


ICONS = [("laptop", "Laptop"), ("desktop", "Desktop"), ("car", "Car"), ("phone", "Phone"), ("tablet", "Tablet"), ("monitor", "Monitor"), ("keyboard", "Keyboard & mouse"),
         ("headphones", "Headphones"), ("earbuds", "Earbuds"), ("speaker", "Speaker"), ("watch", "Watch"), ("charger", "Charger / cable")]


class Category(Sluggable):
    group = models.ForeignKey(Group, on_delete=models.SET_NULL, null=True, blank=True, related_name="categories")
    name = models.CharField(max_length=80)
    image = models.ImageField(upload_to="categories/", blank=True)
    icon = models.CharField(max_length=20, blank=True, choices=ICONS, help_text="Shown on products in this category that have no photo yet")
    sale_mode = models.CharField(
        "how it's sold", max_length=10, default="buy",
        choices=[("buy", "Add to cart and checkout"), ("enquire", "Enquiry / viewing — paid in person")],
        help_text="Cars use 'Enquiry': customers request a viewing and pay in person.")
    order = models.PositiveIntegerField(default=0, help_text="Lower numbers show first")

    class Meta:
        verbose_name_plural = "categories"
        ordering = ["order", "name"]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return storefront(f"/categories/{self.slug}")


class Brand(Sluggable):
    name = models.CharField(max_length=80)
    logo = models.FileField(upload_to="brands/", blank=True, help_text="The brand's official logo — SVG preferred, or a transparent PNG")
    featured = models.BooleanField(default=True, help_text="Show in the scrolling logo strip on the home page")

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return storefront(f"/brands/{self.slug}")


class Product(Sluggable):
    name = models.CharField(max_length=200)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    brand = models.ForeignKey(Brand, on_delete=models.SET_NULL, null=True, blank=True, related_name="products")
    description = models.TextField(blank=True)
    specs = models.JSONField(default=dict, blank=True, help_text='Shown as the specifications table, e.g. {"Processor": "Core i7", "RAM": "16GB"}')
    price = models.DecimalField(max_digits=10, decimal_places=2, help_text="GH₵")
    stock = models.PositiveIntegerField(default=10, help_text="0 shows the product as out of stock")
    warranty = models.CharField(max_length=60, blank=True, help_text="Only fill this in if the product really carries a warranty, e.g. '1 year manufacturer warranty'")
    is_active = models.BooleanField("visible on site", default=True)
    is_featured = models.BooleanField("featured on home", default=False, help_text="Show in the 'Featured' tab on the home page")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return storefront(f"/product/{self.slug}")


class ProductImage(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="products/")
    order = models.PositiveIntegerField(default=0, help_text="The first photo is the main one")

    class Meta:
        ordering = ["order"]
        verbose_name = "photo"

    def __str__(self):
        return ""  # keeps the admin photo rows clean


class Banner(models.Model):
    """Hero slides on the home page."""
    eyebrow = models.CharField(max_length=80, blank=True, help_text="Small label above the title")
    title = models.CharField(max_length=120)
    subtitle = models.CharField(max_length=200, blank=True)
    button_text = models.CharField(max_length=40, default="Shop now")
    link = models.CharField(max_length=200, default="/categories", help_text="Page on the website, e.g. /categories/laptops")
    image = models.ImageField(upload_to="banners/", blank=True, help_text="Wide photo, at least 1920×1080")
    align = models.CharField(max_length=10, default="left", choices=[("left", "Text on the left"), ("center", "Text centred")])
    order = models.PositiveIntegerField(default=0, help_text="Lower numbers show first")
    is_active = models.BooleanField("live", default=True)

    class Meta:
        ordering = ["order"]
        verbose_name = "home page slide"

    def __str__(self):
        return self.title


class Article(Sluggable):
    title = models.CharField(max_length=200)
    excerpt = models.TextField()
    body = models.TextField()
    image = models.ImageField(upload_to="articles/", blank=True)
    tag = models.CharField(max_length=60, blank=True)
    published = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return storefront(f"/blogs/{self.slug}")


class ContactMessage(models.Model):
    name = models.CharField(max_length=120, blank=True)
    email = models.EmailField()
    phone = models.CharField(max_length=40, blank=True)
    message = models.TextField()
    handled = models.BooleanField("replied", default=False)
    created_at = models.DateTimeField("received", auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "contact message"

    def __str__(self):
        return f"{self.email} · {self.created_at:%Y-%m-%d}"


class Subscriber(models.Model):
    email = models.EmailField(unique=True)
    created_at = models.DateTimeField("joined", auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "newsletter subscriber"

    def __str__(self):
        return self.email


class Order(models.Model):
    STATUS = [("pending", "New order"), ("confirmed", "Confirmed with customer"), ("paid", "Paid"), ("shipped", "Shipped"),
              ("delivered", "Delivered"), ("cancelled", "Cancelled")]
    PAYMENT = [("manual", "Arranged manually"), ("momo", "Mobile Money"), ("card", "Card"), ("cod", "Pay on delivery")]
    PAYMENT_STATUS = [("unpaid", "Not paid"), ("paid", "Paid"), ("refunded", "Refunded")]

    reference = models.CharField(max_length=20, unique=True, blank=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="orders",
                             verbose_name="customer account")
    customer_name = models.CharField(max_length=120)
    email = models.EmailField()
    phone = models.CharField(max_length=40)
    address = models.TextField()
    city = models.CharField(max_length=80)
    payment_method = models.CharField(max_length=10, choices=PAYMENT, default="manual", help_text="Set this once you agree payment with the customer")
    payment_status = models.CharField(max_length=10, choices=PAYMENT_STATUS, default="unpaid")
    paid_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=STATUS, default="pending")
    total = models.DecimalField("estimated total", max_digits=12, decimal_places=2, default=Decimal("0"),
                                help_text="Calculated from catalogue prices when the request was sent")
    notes = models.TextField(blank=True, verbose_name="Customer specs / requirements")
    staff_notes = models.TextField(blank=True, help_text="Private — not shown to the customer")
    created_at = models.DateTimeField("received", auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "order"

    def __str__(self):
        return self.reference

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.reference:
            self.reference = f"ET{self.pk:06d}"
            super().save(update_fields=["reference"])

    def mark_paid(self):
        """Record payment once (by staff, after the customer pays) and take the items out of stock. Returns True if this call marked it."""
        with transaction.atomic():
            order = Order.objects.select_for_update().get(pk=self.pk)
            if order.payment_status == "paid":
                return False
            for item in order.items.select_related("product"):
                if item.product_id:
                    Product.objects.filter(pk=item.product_id, stock__gte=item.quantity).update(stock=F("stock") - item.quantity)
            order.payment_status = "paid"
            order.paid_at = timezone.now()
            if order.status in ("pending", "confirmed"):
                order.status = "paid"
            order.save(update_fields=["payment_status", "paid_at", "status"])
        self.refresh_from_db()
        return True


class OrderItem(models.Model):
    """A line on an order. Name and price are copied at order time so later catalogue edits don't change it."""
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True)
    name = models.CharField(max_length=200)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField(default=1)

    def __str__(self):
        return ""  # name is already shown in the row

    @property
    def line_total(self):
        return self.unit_price * self.quantity


class CustomerProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    phone = models.CharField(max_length=40, blank=True)
    address = models.TextField(blank=True)
    city = models.CharField(max_length=80, blank=True)

    def __str__(self):
        return self.user.email


class LoginCode(models.Model):
    """Six-digit sign-in code sent by email. Only a hash is stored."""
    email = models.EmailField(db_index=True)
    code_hash = models.CharField(max_length=64)
    attempts = models.PositiveSmallIntegerField(default=0)
    used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    class Meta:
        ordering = ["-created_at"]


class Enquiry(models.Model):
    """Viewing / purchase enquiry for products sold in person (cars)."""
    STATUS = [("new", "New"), ("contacted", "Contacted"), ("viewing", "Viewing booked"), ("sold", "Sold"), ("closed", "Closed")]
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True, related_name="enquiries")
    product_name = models.CharField(max_length=200)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    name = models.CharField(max_length=120)
    email = models.EmailField()
    phone = models.CharField(max_length=40)
    preferred_date = models.DateField("preferred viewing date", null=True, blank=True)
    message = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=STATUS, default="new")
    staff_notes = models.TextField(blank=True, help_text="Private — not shown to the customer")
    created_at = models.DateTimeField("received", auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "car enquiry"
        verbose_name_plural = "car enquiries"

    def __str__(self):
        return f"{self.product_name} — {self.name}"


class WishlistItem(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="wishlist")
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["user", "product"], name="unique_wishlist_item")]


class ProductView(models.Model):
    """A product page view, used by the recommendation engine."""
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="views")
    visitor = models.CharField(max_length=40, db_index=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)


class Customer(User):
    """Admin view of shopper accounts (staff are listed separately)."""

    class Meta:
        proxy = True
        verbose_name = "customer"
