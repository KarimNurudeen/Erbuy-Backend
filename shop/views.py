from django.conf import settings
from django.contrib.auth.models import User
from django.db.models import Count, Exists, OuterRef, Q
from rest_framework import generics, permissions, status
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle, ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from . import emails, login_codes
from .models import (Article, Banner, Brand, Category, CustomerProfile, Group, Order, Product,
                     ProductImage, ProductView, Subscriber, WishlistItem)
from .recommend import engine
from .serializers import (ArticleSerializer, BannerSerializer, BrandSerializer, CategorySerializer, ContactSerializer,
                          EnquirySerializer, GroupSerializer, MeSerializer, OrderCreateSerializer, OrderOut,
                          ProductDetailSerializer, ProductListSerializer, SubscriberSerializer)


class Pager(PageNumberPagination):
    page_size = 12
    page_size_query_param = "page_size"
    max_page_size = 48


def active_products():
    # products that have a photo are listed first by default
    return (Product.objects.filter(is_active=True).select_related("brand", "category", "category__group").prefetch_related("images")
            .annotate(has_image=Exists(ProductImage.objects.filter(product=OuterRef("pk"))))
            .order_by("-has_image", "-created_at"))


def products_out(request, items):
    return ProductListSerializer(items, many=True, context={"request": request}).data


# ------------------------------------------------------------------ catalogue
class ProductList(generics.ListAPIView):
    serializer_class = ProductListSerializer
    pagination_class = Pager

    def get_queryset(self):
        qs = active_products()
        p = self.request.query_params
        if p.get("category"):
            qs = qs.filter(category__slug=p["category"])
        if p.get("brand"):
            qs = qs.filter(brand__slug=p["brand"])
        if p.get("q"):
            qs = qs.filter(Q(name__icontains=p["q"]) | Q(brand__name__icontains=p["q"]) | Q(category__name__icontains=p["q"]))
        if p.get("group"):
            qs = qs.filter(Q(category__group__slug=p["group"]) | Q(category__group__name=p["group"]))
        if p.get("featured") == "1":
            qs = qs.filter(is_featured=True)
        if p.get("min_price"):
            qs = qs.filter(price__gte=p["min_price"])
        if p.get("max_price"):
            qs = qs.filter(price__lte=p["max_price"])
        order = {"price_asc": "price", "price_desc": "-price", "newest": "-created_at"}.get(p.get("sort"))
        return qs.order_by(order, "-has_image") if order else qs


class ProductDetail(generics.RetrieveAPIView):
    serializer_class = ProductDetailSerializer
    lookup_field = "slug"

    def get_queryset(self):
        return active_products()


class RelatedProducts(generics.ListAPIView):
    serializer_class = ProductListSerializer
    pagination_class = None

    def get_queryset(self):
        p = generics.get_object_or_404(Product, slug=self.kwargs["slug"])
        return engine().similar(p, 4)


class CategoryList(generics.ListAPIView):
    serializer_class = CategorySerializer
    pagination_class = None

    def get_queryset(self):
        return Category.objects.select_related("group").annotate(product_count=Count("products", filter=Q(products__is_active=True)))


class CatalogGroups(generics.ListAPIView):
    """Departments with their categories and product counts."""
    serializer_class = GroupSerializer
    pagination_class = None
    queryset = Group.objects.prefetch_related("categories__group")

    def list(self, request, *args, **kwargs):
        counts = dict(Category.objects.annotate(n=Count("products", filter=Q(products__is_active=True))).values_list("id", "n"))
        data = GroupSerializer(self.get_queryset(), many=True, context={"request": request}).data
        for g in data:
            for c in g["categories"]:
                c["product_count"] = counts.get(c["id"], 0)
        return Response(data)


class BrandList(generics.ListAPIView):
    serializer_class = BrandSerializer
    pagination_class = None

    def get_queryset(self):
        qs = Brand.objects.annotate(product_count=Count("products", filter=Q(products__is_active=True)))
        return qs.filter(featured=True) if self.request.query_params.get("featured") else qs


class BannerList(generics.ListAPIView):
    serializer_class = BannerSerializer
    pagination_class = None
    queryset = Banner.objects.filter(is_active=True)


class ArticleList(generics.ListAPIView):
    serializer_class = ArticleSerializer
    pagination_class = Pager
    queryset = Article.objects.filter(published=True)


class ArticleDetail(generics.RetrieveAPIView):
    serializer_class = ArticleSerializer
    lookup_field = "slug"
    queryset = Article.objects.filter(published=True)


# ------------------------------------------------------------------ recommendations
class Recommendations(APIView):
    """?product=<slug>&kind=similar|also_bought  ·  ?kind=for_you&visitor=<id>  ·  ?kind=popular"""

    def get(self, request):
        p = request.query_params
        limit = min(int(p.get("limit", 4) or 4), 12)
        kind = p.get("kind", "similar")
        rec = engine()
        if kind in ("similar", "also_bought"):
            product = generics.get_object_or_404(Product, slug=p.get("product", ""), is_active=True)
            items = rec.similar(product, limit) if kind == "similar" else rec.also_bought(product, limit)
        elif kind == "for_you":
            user = request.user if request.user.is_authenticated else None
            items = rec.for_visitor(user=user, visitor=p.get("visitor", "")[:40], limit=limit)
        else:
            items = rec.popular(limit)
        return Response(products_out(request, items))


class TrackView(APIView):
    throttle_classes = [AnonRateThrottle]

    def post(self, request):
        product = Product.objects.filter(slug=request.data.get("product", ""), is_active=True).first()
        visitor = str(request.data.get("visitor", ""))[:40]
        if product and visitor:
            ProductView.objects.create(product=product, visitor=visitor,
                                       user=request.user if request.user.is_authenticated else None)
        return Response(status=status.HTTP_204_NO_CONTENT)


# ------------------------------------------------------------------ forms
class ContactCreate(generics.CreateAPIView):
    serializer_class = ContactSerializer


class SubscribeCreate(APIView):
    def post(self, request):
        s = SubscriberSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        Subscriber.objects.get_or_create(email=s.validated_data["email"].lower())
        return Response({"ok": True}, status=status.HTTP_201_CREATED)


class EnquiryCreate(generics.CreateAPIView):
    serializer_class = EnquirySerializer

    def perform_create(self, serializer):
        emails.enquiry_received(serializer.save())


# ------------------------------------------------------------------ orders
class OrderCreate(generics.CreateAPIView):
    serializer_class = OrderCreateSerializer

    def perform_create(self, serializer):
        emails.order_received(serializer.save())


class OrderTrack(APIView):
    def get(self, request):
        ref, email = request.query_params.get("reference", "").upper(), request.query_params.get("email", "").lower()
        o = Order.objects.filter(reference=ref, email__iexact=email).first()
        if not o:
            return Response({"detail": "No order found for that reference and email."}, status=404)
        return Response({"reference": o.reference, "status": o.get_status_display(), "payment": o.get_payment_status_display(),
                         "total": o.total, "created_at": o.created_at,
                         "items": [{"name": i.name, "quantity": i.quantity} for i in o.items.all()]})


# ------------------------------------------------------------------ accounts
def tokens_for(user):
    refresh = RefreshToken.for_user(user)
    return {"access": str(refresh.access_token), "refresh": str(refresh)}


class RequestCode(APIView):
    throttle_scope = "login_code"
    throttle_classes = [ScopedRateThrottle]

    def post(self, request):
        email = str(request.data.get("email", "")).strip()
        from django.core.validators import validate_email
        from django.core.exceptions import ValidationError
        try:
            validate_email(email)
        except ValidationError:
            return Response({"detail": "Enter a valid email address."}, status=400)
        try:
            login_codes.issue(email)
        except login_codes.CodeError as e:
            return Response({"detail": str(e)}, status=e.status)
        return Response({"sent": True, "expires_in_minutes": settings.LOGIN_CODE_MINUTES})


class VerifyCode(APIView):
    throttle_scope = "login_verify"
    throttle_classes = [ScopedRateThrottle]

    def post(self, request):
        try:
            user, created = login_codes.verify(str(request.data.get("email", "")), str(request.data.get("code", "")))
        except login_codes.CodeError as e:
            return Response({"detail": str(e)}, status=e.status)
        return Response({**tokens_for(user), "new": created, "user": MeSerializer(user).data})


class Logout(APIView):
    def post(self, request):
        try:
            RefreshToken(request.data.get("refresh", "")).blacklist()
        except TokenError:
            pass
        return Response(status=204)


class Me(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        CustomerProfile.objects.get_or_create(user=request.user)
        return Response(MeSerializer(request.user).data)

    def patch(self, request):
        CustomerProfile.objects.get_or_create(user=request.user)
        s = MeSerializer(request.user, data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        s.save()
        return Response(MeSerializer(User.objects.get(pk=request.user.pk)).data)


class MyOrders(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = OrderOut
    pagination_class = Pager

    def get_queryset(self):
        return Order.objects.filter(user=self.request.user).prefetch_related("items__product")


class Wishlist(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        ids = list(WishlistItem.objects.filter(user=request.user).values_list("product_id", flat=True))
        found = {p.id: p for p in active_products().filter(id__in=ids)}
        return Response(products_out(request, [found[i] for i in ids if i in found]))

    def post(self, request):
        product = generics.get_object_or_404(Product, id=request.data.get("product"), is_active=True)
        WishlistItem.objects.get_or_create(user=request.user, product=product)
        return Response(status=201)


class WishlistRemove(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request, product_id):
        WishlistItem.objects.filter(user=request.user, product_id=product_id).delete()
        return Response(status=204)
