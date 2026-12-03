from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Brand, Category, ContactMessage, Group, Order, Product, Subscriber


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        g = Group.objects.create(name="Computing")
        cls.cat = Category.objects.create(name="Laptops", group=g, icon="laptop")
        cls.brand = Brand.objects.create(name="HP")
        cls.p = Product.objects.create(name="HP EliteBook", category=cls.cat, brand=cls.brand, price=Decimal("9000"), stock=3, is_featured=True)
        cls.hidden = Product.objects.create(name="Hidden", category=cls.cat, price=Decimal("1"), is_active=False)


class StorefrontApi(Base):
    def test_lists_and_filters(self):
        r = self.client.get("/api/products/?category=laptops&featured=1&group=Computing")
        self.assertEqual(r.status_code, 200)
        self.assertEqual([p["slug"] for p in r.json()["results"]], [self.p.slug])  # hidden product excluded
        for url in ["/api/categories/", "/api/catalog/", "/api/brands/", "/api/banners/", "/api/articles/",
                    f"/api/products/{self.p.slug}/", f"/api/products/{self.p.slug}/related/"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.assertEqual(self.client.get("/api/products/hidden/").status_code, 404)

    def test_order_total_is_computed_server_side_and_trackable(self):
        r = self.client.post("/api/orders/", {
            "customer_name": "Ama Mensah", "email": "ama@example.com", "phone": "0200000000",
            "address": "1 Street", "city": "Kumasi", "notes": "16GB RAM please",
            "items": [{"product": self.p.id, "quantity": 2}], "total": "1.00",
        }, content_type="application/json")
        self.assertEqual(r.status_code, 201, r.content)
        body = r.json()
        self.assertEqual(Decimal(body["total"]), Decimal("18000"))
        self.assertEqual(body["status"], "pending")
        t = self.client.get(f"/api/orders/track/?reference={body['reference']}&email=AMA@example.com")
        self.assertEqual(t.status_code, 200)
        self.assertEqual(t.json()["items"][0]["quantity"], 2)
        self.assertEqual(self.client.get(f"/api/orders/track/?reference={body['reference']}&email=x@y.z").status_code, 404)

    def test_order_rejects_hidden_or_missing_products(self):
        r = self.client.post("/api/orders/", {"customer_name": "A", "email": "a@b.co", "phone": "1", "address": "x", "city": "y",
                                               "items": [{"product": self.hidden.id, "quantity": 1}]}, content_type="application/json")
        self.assertEqual(r.status_code, 400)
        self.assertFalse(Order.objects.exists())

    def test_contact_and_subscribe(self):
        self.assertEqual(self.client.post("/api/contact/", {"email": "a@b.co", "message": "Hi"}, content_type="application/json").status_code, 201)
        self.assertEqual(ContactMessage.objects.count(), 1)
        for _ in range(2):
            self.assertEqual(self.client.post("/api/subscribe/", {"email": "A@b.co"}, content_type="application/json").status_code, 201)
        self.assertEqual(Subscriber.objects.count(), 1)

    @override_settings(CORS_ALLOWED_ORIGINS=["https://shop.example.com"])
    def test_cors_allows_the_storefront(self):
        r = self.client.get("/api/brands/", HTTP_ORIGIN="https://shop.example.com")
        self.assertEqual(r["Access-Control-Allow-Origin"], "https://shop.example.com")
        r = self.client.get("/api/brands/", HTTP_ORIGIN="https://evil.example.com")
        self.assertNotIn("Access-Control-Allow-Origin", r)


class AdminPages(Base):
    def setUp(self):
        self.client.force_login(User.objects.create_superuser("owner", "o@example.com", "pw-123456789"))
        Order.objects.create(customer_name="Kofi", email="k@example.com", phone="1", address="x", city="Accra")

    def test_dashboard_and_every_screen_load(self):
        r = self.client.get(reverse("admin:index"))
        self.assertContains(r, "New requests")
        self.assertContains(r, "Latest order requests")
        for name in ["order", "contactmessage", "subscriber", "product", "category", "group", "brand", "banner", "article"]:
            self.assertEqual(self.client.get(reverse(f"admin:shop_{name}_changelist")).status_code, 200, name)
        self.assertEqual(self.client.get(reverse("admin:auth_user_changelist")).status_code, 200)
        for url in [reverse("admin:shop_product_change", args=[self.p.pk]), reverse("admin:shop_product_add"),
                    reverse("admin:shop_order_change", args=[Order.objects.first().pk])]:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_orders_cannot_be_created_in_admin(self):
        self.assertEqual(self.client.get(reverse("admin:shop_order_add")).status_code, 403)

    def test_auth_groups_hidden(self):
        self.assertNotContains(self.client.get(reverse("admin:index")), "/admin/auth/group/")

    def test_view_on_site_points_to_storefront(self):
        self.assertTrue(self.p.get_absolute_url().endswith(f"/product/{self.p.slug}"))


class Login(TestCase):
    def test_direct_login_lands_on_dashboard(self):
        User.objects.create_superuser("owner", "o@example.com", "pw-123456789")
        r = self.client.post(reverse("admin:login"), {"username": "owner", "password": "pw-123456789"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r["Location"], reverse("admin:index"))
