from django.db.models import Count, Exists, OuterRef, Q
from rest_framework import generics, status
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Article, Banner, Brand, Category, Group, Product, ProductImage
from .serializers import (ArticleSerializer, BannerSerializer, BrandSerializer, CategorySerializer,
                          ContactSerializer, GroupSerializer, OrderCreateSerializer,
                          ProductDetailSerializer, ProductListSerializer, SubscriberSerializer)
from .models import Subscriber


class Pager(PageNumberPagination):
    page_size = 12
    page_size_query_param = "page_size"
    max_page_size = 48


def active_products():
    # products that have a photo are listed first by default
    return (Product.objects.filter(is_active=True).select_related("brand", "category").prefetch_related("images")
            .annotate(has_image=Exists(ProductImage.objects.filter(product=OuterRef("pk"))))
            .order_by("-has_image", "-created_at"))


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
            qs = qs.filter(category__group__name=p["group"])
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

    def get_queryset(self):
        p = generics.get_object_or_404(Product, slug=self.kwargs["slug"])
        return active_products().filter(category=p.category).exclude(pk=p.pk)[:4]


class CategoryList(generics.ListAPIView):
    serializer_class = CategorySerializer
    pagination_class = None

    def get_queryset(self):
        return Category.objects.annotate(product_count=Count("products", filter=Q(products__is_active=True)))


class CatalogGroups(generics.ListAPIView):
    """Categories grouped for the /categories page, with product counts."""
    serializer_class = GroupSerializer
    pagination_class = None
    queryset = Group.objects.prefetch_related("categories")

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


class ContactCreate(generics.CreateAPIView):
    serializer_class = ContactSerializer


class SubscribeCreate(APIView):
    def post(self, request):
        s = SubscriberSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        Subscriber.objects.get_or_create(email=s.validated_data["email"].lower())
        return Response({"ok": True}, status=status.HTTP_201_CREATED)


class OrderCreate(generics.CreateAPIView):
    serializer_class = OrderCreateSerializer


class OrderTrack(APIView):
    def get(self, request):
        from .models import Order
        ref, email = request.query_params.get("reference", "").upper(), request.query_params.get("email", "").lower()
        o = Order.objects.filter(reference=ref, email__iexact=email).first()
        if not o:
            return Response({"detail": "No order found for that reference and email."}, status=404)
        return Response({"reference": o.reference, "status": o.get_status_display(), "total": o.total,
                         "created_at": o.created_at, "items": [{"name": i.name, "quantity": i.quantity} for i in o.items.all()]})
