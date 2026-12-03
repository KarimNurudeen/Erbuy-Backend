from rest_framework import serializers

from .models import (Article, Banner, Brand, Category, ContactMessage, Group, Order, OrderItem,
                     Product, Subscriber)


def abs_url(request, f):
    if not f:
        return None
    return request.build_absolute_uri(f.url) if request else f.url


class BrandSerializer(serializers.ModelSerializer):
    logo = serializers.SerializerMethodField()
    product_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Brand
        fields = ("id", "name", "slug", "logo", "product_count")

    def get_logo(self, o):
        return abs_url(self.context.get("request"), o.logo)


class CategorySerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()
    product_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Category
        fields = ("id", "name", "slug", "image", "icon", "product_count")

    def get_image(self, o):
        return abs_url(self.context.get("request"), o.image)


class GroupSerializer(serializers.ModelSerializer):
    categories = serializers.SerializerMethodField()

    class Meta:
        model = Group
        fields = ("id", "name", "categories")

    def get_categories(self, g):
        return CategorySerializer(g.categories.all(), many=True, context=self.context).data


class ProductListSerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()
    brand = serializers.CharField(source="brand.name", default=None)
    brand_slug = serializers.CharField(source="brand.slug", default=None)
    category = serializers.CharField(source="category.name")
    category_slug = serializers.CharField(source="category.slug")
    category_icon = serializers.CharField(source="category.icon")

    class Meta:
        model = Product
        fields = ("id", "name", "slug", "image", "brand", "brand_slug", "category", "category_slug", "category_icon",
                  "price", "stock", "is_featured")

    def get_image(self, o):
        first = o.images.first()
        return abs_url(self.context.get("request"), first.image) if first else None


class ProductDetailSerializer(ProductListSerializer):
    images = serializers.SerializerMethodField()

    class Meta(ProductListSerializer.Meta):
        fields = ProductListSerializer.Meta.fields + ("description", "specs", "warranty", "images")

    def get_images(self, o):
        return [abs_url(self.context.get("request"), i.image) for i in o.images.all()]


class BannerSerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()

    class Meta:
        model = Banner
        fields = ("id", "eyebrow", "title", "subtitle", "button_text", "link", "image", "align")

    def get_image(self, o):
        return abs_url(self.context.get("request"), o.image)


class ArticleSerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()

    class Meta:
        model = Article
        fields = ("id", "title", "slug", "excerpt", "body", "image", "tag", "created_at")

    def get_image(self, o):
        return abs_url(self.context.get("request"), o.image)


class ContactSerializer(serializers.ModelSerializer):
    class Meta:
        model = ContactMessage
        fields = ("name", "email", "phone", "message")


class SubscriberSerializer(serializers.ModelSerializer):
    class Meta:
        model = Subscriber
        fields = ("email",)
        extra_kwargs = {"email": {"validators": []}}


class OrderItemInput(serializers.Serializer):
    product = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1, max_value=20)


class OrderCreateSerializer(serializers.ModelSerializer):
    items = OrderItemInput(many=True, write_only=True, allow_empty=False)

    class Meta:
        model = Order
        fields = ("reference", "customer_name", "email", "phone", "address", "city", "notes", "items", "total", "status")
        read_only_fields = ("reference", "total", "status")

    def create(self, data):
        items = data.pop("items")
        products = {p.id: p for p in Product.objects.filter(id__in=[i["product"] for i in items], is_active=True)}
        missing = [i["product"] for i in items if i["product"] not in products]
        if missing:
            raise serializers.ValidationError({"items": "Some products are no longer available."})
        order = Order.objects.create(**data)
        total = 0
        for i in items:
            p = products[i["product"]]
            OrderItem.objects.create(order=order, product=p, name=p.name, unit_price=p.price, quantity=i["quantity"])
            total += p.price * i["quantity"]
        order.total = total  # computed server-side, never trusted from the client
        order.save(update_fields=["total"])
        return order
