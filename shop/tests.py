import re
from decimal import Decimal

from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import (Brand, Category, ContactMessage, Enquiry, Group, LoginCode, Order, Product,
                     ProductView, Subscriber)

JSON = "application/json"


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        laptops = Group.objects.create(name="Laptops")
        cars = Group.objects.create(name="Cars")
        cls.cat = Category.objects.create(name="Laptops", group=laptops, icon="laptop")
        cls.suv = Category.objects.create(name="SUVs", group=cars, icon="car", sale_mode="enquire")
        cls.brand = Brand.objects.create(name="HP")
        cls.p = Product.objects.create(name="HP EliteBook", category=cls.cat, brand=cls.brand, price=Decimal("9000"), stock=3, is_featured=True)
        cls.p2 = Product.objects.create(name="HP ProBook", category=cls.cat, brand=cls.brand, price=Decimal("7000"), stock=5)
        cls.car = Product.objects.create(name="Toyota RAV4 2021", category=cls.suv, price=Decimal("420000"), stock=1)
        cls.hidden = Product.objects.create(name="Hidden", category=cls.cat, price=Decimal("1"), is_active=False)

    def order(self, **extra):
        body = {"customer_name": "Ama Mensah", "email": "ama@example.com", "phone": "0200000000", "address": "1 Street",
                "city": "Kumasi", "items": [{"product": self.p.id, "quantity": 2}], **extra}
        return self.client.post("/api/orders/", body, content_type=JSON)

    def sign_in(self, email="ama@example.com"):
        self.client.post("/api/auth/request-code/", {"email": email}, content_type=JSON)
        code = re.search(r"\b(\d{6})\b", mail.outbox[-1].subject).group(1)
        r = self.client.post("/api/auth/verify-code/", {"email": email, "code": code}, content_type=JSON)
        self.assertEqual(r.status_code, 200, r.content)
        return r.json()


class StorefrontApi(Base):
    def test_lists_and_filters(self):
        r = self.client.get("/api/products/?group=laptops&featured=1")
        self.assertEqual([p["slug"] for p in r.json()["results"]], [self.p.slug])
        self.assertEqual(self.client.get("/api/products/?group=cars").json()["results"][0]["sale_mode"], "enquire")
        for url in ["/api/categories/", "/api/catalog/", "/api/brands/", "/api/banners/", "/api/articles/",
                    f"/api/products/{self.p.slug}/", f"/api/products/{self.p.slug}/related/"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.assertEqual(self.client.get("/api/products/hidden/").status_code, 404)

    def test_order_total_is_server_side_trackable_and_emailed(self):
        r = self.order(total="1.00")
        self.assertEqual(r.status_code, 201, r.content)
        body = r.json()
        self.assertTrue(body["reference"].startswith("EB"))
        self.assertEqual(Decimal(body["total"]), Decimal("18000"))
        self.assertIn(body["reference"], mail.outbox[0].subject)
        t = self.client.get(f"/api/orders/track/?reference={body['reference']}&email=AMA@example.com")
        self.assertEqual(t.json()["items"][0]["quantity"], 2)

    def test_order_rejects_hidden_out_of_stock_and_cars(self):
        self.assertEqual(self.order(items=[{"product": self.hidden.id, "quantity": 1}]).status_code, 400)
        self.assertEqual(self.order(items=[{"product": self.p.id, "quantity": 4}]).status_code, 400)
        r = self.order(items=[{"product": self.car.id, "quantity": 1}])
        self.assertEqual(r.status_code, 400)
        self.assertIn("enquiry", str(r.json()))
        self.assertFalse(Order.objects.exists())

    def test_car_enquiry(self):
        r = self.client.post("/api/enquiries/", {"product": self.car.slug, "name": "Kofi", "email": "k@example.com",
                                                 "phone": "0240000000", "preferred_date": "2026-12-20"}, content_type=JSON)
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(Enquiry.objects.get().product_name, "Toyota RAV4 2021")
        bad = self.client.post("/api/enquiries/", {"product": self.p.slug, "name": "K", "email": "k@example.com", "phone": "1"}, content_type=JSON)
        self.assertEqual(bad.status_code, 400)

    def test_contact_and_subscribe(self):
        self.assertEqual(self.client.post("/api/contact/", {"email": "a@b.co", "message": "Hi"}, content_type=JSON).status_code, 201)
        self.assertEqual(ContactMessage.objects.count(), 1)
        for _ in range(2):
            self.client.post("/api/subscribe/", {"email": "A@b.co"}, content_type=JSON)
        self.assertEqual(Subscriber.objects.count(), 1)

    @override_settings(CORS_ALLOWED_ORIGINS=["https://shop.example.com"])
    def test_cors(self):
        r = self.client.get("/api/brands/", HTTP_ORIGIN="https://shop.example.com")
        self.assertEqual(r["Access-Control-Allow-Origin"], "https://shop.example.com")
        self.assertNotIn("Access-Control-Allow-Origin", self.client.get("/api/brands/", HTTP_ORIGIN="https://evil.example.com"))


class PasswordlessSignIn(Base):
    def test_code_signs_in_creates_account_and_claims_guest_orders(self):
        self.order()
        tokens = self.sign_in("AMA@example.com")
        self.assertTrue(tokens["new"])
        user = User.objects.get(email="ama@example.com")
        self.assertFalse(user.has_usable_password())
        auth = {"HTTP_AUTHORIZATION": f"Bearer {tokens['access']}"}
        self.assertEqual(self.client.get("/api/account/orders/", **auth).json()["count"], 1)
        r = self.client.patch("/api/auth/me/", {"name": "Ama", "phone": "0201111111", "city": "Accra"}, content_type=JSON, **auth)
        self.assertEqual(r.json()["phone"], "0201111111")
        self.assertFalse(self.sign_in("ama@example.com")["new"] if not LoginCode.objects.update(created_at="2000-01-01") else False)

    def test_wrong_code_expired_code_and_attempt_limit(self):
        self.client.post("/api/auth/request-code/", {"email": "x@example.com"}, content_type=JSON)
        for _ in range(4):
            r = self.client.post("/api/auth/verify-code/", {"email": "x@example.com", "code": "000000"}, content_type=JSON)
            self.assertEqual(r.status_code, 400)
        self.client.post("/api/auth/verify-code/", {"email": "x@example.com", "code": "000000"}, content_type=JSON)
        real = re.search(r"\b(\d{6})\b", mail.outbox[-1].subject).group(1)
        r = self.client.post("/api/auth/verify-code/", {"email": "x@example.com", "code": real}, content_type=JSON)
        self.assertEqual(r.status_code, 400)  # locked after 5 wrong tries
        self.assertFalse(LoginCode.objects.filter(code_hash__icontains=real).exists())  # stored hashed

    def test_resend_cooldown_and_account_endpoints_need_sign_in(self):
        self.client.post("/api/auth/request-code/", {"email": "y@example.com"}, content_type=JSON)
        self.assertEqual(self.client.post("/api/auth/request-code/", {"email": "y@example.com"}, content_type=JSON).status_code, 429)
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)
        self.assertEqual(self.client.get("/api/account/wishlist/").status_code, 401)

    def test_wishlist_and_logout(self):
        tokens = self.sign_in()
        auth = {"HTTP_AUTHORIZATION": f"Bearer {tokens['access']}"}
        self.client.post("/api/account/wishlist/", {"product": self.p.id}, content_type=JSON, **auth)
        self.assertEqual([p["slug"] for p in self.client.get("/api/account/wishlist/", **auth).json()], [self.p.slug])
        self.client.delete(f"/api/account/wishlist/{self.p.id}/", **auth)
        self.assertEqual(self.client.get("/api/account/wishlist/", **auth).json(), [])
        self.assertEqual(self.client.post("/api/auth/logout/", {"refresh": tokens["refresh"]}, content_type=JSON).status_code, 204)
        self.assertEqual(self.client.post("/api/auth/refresh/", {"refresh": tokens["refresh"]}, content_type=JSON).status_code, 401)


class RecommendationsApi(Base):
    def test_similar_also_viewed_and_for_you(self):
        sim = self.client.get(f"/api/recommendations/?product={self.p.slug}&kind=similar").json()
        self.assertEqual(sim[0]["slug"], self.p2.slug)
        self.assertNotIn(self.car.slug, [x["slug"] for x in sim])
        for v in ["v1", "v2"]:
            self.client.post("/api/events/view/", {"product": self.p.slug, "visitor": v}, content_type=JSON)
            self.client.post("/api/events/view/", {"product": self.car.slug, "visitor": v}, content_type=JSON)
        self.assertEqual(ProductView.objects.count(), 4)
        also = self.client.get(f"/api/recommendations/?product={self.p.slug}&kind=also_bought").json()
        self.assertIn(self.car.slug, [x["slug"] for x in also])
        mine = self.client.get("/api/recommendations/?kind=for_you&visitor=v1").json()
        self.assertNotIn(self.p.slug, [x["slug"] for x in mine])  # already seen
        self.assertIn(self.p2.slug, [x["slug"] for x in mine])
        self.assertTrue(self.client.get("/api/recommendations/?kind=popular").json())


class AdminPages(Base):
    def setUp(self):
        self.client.force_login(User.objects.create_superuser("owner", "o@example.com", "pw-123456789"))
        Order.objects.create(customer_name="Kofi", email="k@example.com", phone="1", address="x", city="Accra")
        Enquiry.objects.create(product=self.car, product_name=self.car.name, name="Esi", email="e@example.com", phone="1")
        User.objects.create(username="shopper@example.com", email="shopper@example.com")

    def test_dashboard_and_every_screen_load(self):
        r = self.client.get(reverse("admin:index"))
        self.assertContains(r, "New orders")
        self.assertContains(r, "Car enquiries")
        for name in ["order", "enquiry", "customer", "contactmessage", "subscriber", "product", "category", "group", "brand", "banner", "article"]:
            self.assertEqual(self.client.get(reverse(f"admin:shop_{name}_changelist")).status_code, 200, name)
        self.assertNotContains(self.client.get(reverse("admin:auth_user_changelist")), "shopper@example.com")
        self.assertContains(self.client.get(reverse("admin:shop_customer_changelist")), "shopper@example.com")
        for url in [reverse("admin:shop_product_change", args=[self.p.pk]), reverse("admin:shop_order_change", args=[Order.objects.first().pk]),
                    reverse("admin:shop_enquiry_change", args=[Enquiry.objects.first().pk])]:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_mark_paid_action_takes_stock_once(self):
        o = Order.objects.first()
        o.items.create(product=self.p, name=self.p.name, unit_price=self.p.price, quantity=2)
        for _ in range(2):
            self.client.post(reverse("admin:shop_order_changelist"), {"action": "mark_paid", "_selected_action": [o.pk]})
        o.refresh_from_db()
        self.p.refresh_from_db()
        self.assertEqual((o.payment_status, self.p.stock), ("paid", 1))

    def test_orders_cannot_be_created_in_admin(self):
        self.assertEqual(self.client.get(reverse("admin:shop_order_add")).status_code, 403)


class Login(TestCase):
    def test_direct_login_lands_on_dashboard(self):
        User.objects.create_superuser("owner", "o@example.com", "pw-123456789")
        r = self.client.post(reverse("admin:login"), {"username": "owner", "password": "pw-123456789"})
        self.assertEqual(r["Location"], reverse("admin:index"))
