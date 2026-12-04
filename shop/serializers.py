from rest_framework import serializers

from .models import (Article, Banner, Brand, Category, ContactMessage, CustomerProfile, Enquiry, Group, Order,
                     OrderItem, Product, Subscriber)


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
    group_slug = serializers.CharField(source="group.slug", default=None)

    class Meta:
        model = Category
        fields = ("id", "name", "slug", "image", "icon", "sale_mode", "group_slug", "product_count")

    def get_image(self, o):
        return abs_url(self.context.get("request"), o.image)


class GroupSerializer(serializers.ModelSerializer):
    categories = serializers.SerializerMethodField()

    class Meta:
        model = Group
        fields = ("id", "name", "slug", "categories")

    def get_categories(self, g):
        return CategorySerializer(g.categories.all(), many=True, context=self.context).data


class ProductListSerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()
    brand = serializers.CharField(source="brand.name", default=None)
    brand_slug = serializers.CharField(source="brand.slug", default=None)
    category = serializers.CharField(source="category.name")
    category_slug = serializers.CharField(source="category.slug")
    category_icon = serializers.CharField(source="category.icon")
    group = serializers.CharField(source="category.group.name", default=None)
    group_slug = serializers.CharField(source="category.group.slug", default=None)
    sale_mode = serializers.CharField(source="category.sale_mode")

    class Meta:
        model = Product
        fields = ("id", "name", "slug", "image", "brand", "brand_slug", "category", "category_slug", "category_icon",
                  "group", "group_slug", "sale_mode", "price", "stock", "is_featured")

    def get_image(self, o):
        imgs = o.images.all()
        return abs_url(self.context.get("request"), imgs[0].image) if imgs else None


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


# ------------------------------------------------------------------ orders
class OrderItemInput(serializers.Serializer):
    product = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1, max_value=20)


class OrderItemOut(serializers.ModelSerializer):
    product_slug = serializers.CharField(source="product.slug", default=None)

    class Meta:
        model = OrderItem
        fields = ("name", "product_slug", "unit_price", "quantity")


class OrderCreateSerializer(serializers.ModelSerializer):
    items = OrderItemInput(many=True, write_only=True, allow_empty=False)

    class Meta:
        model = Order
        fields = ("reference", "customer_name", "email", "phone", "address", "city", "notes", "items", "total",
                  "status", "payment_status")
        read_only_fields = ("reference", "total", "status", "payment_status")

    def validate_items(self, items):
        ids = [i["product"] for i in items]
        products = {p.id: p for p in Product.objects.filter(id__in=ids, is_active=True).select_related("category")}
        if any(i not in products for i in ids):
            raise serializers.ValidationError("Some products are no longer available.")
        for i in items:
            p = products[i["product"]]
            if p.category.sale_mode == "enquire":
                raise serializers.ValidationError(f"{p.name} is sold by enquiry — request a viewing on its page.")
            if i["quantity"] > p.stock:
                raise serializers.ValidationError(f"Only {p.stock} left of {p.name}." if p.stock else f"{p.name} is out of stock.")
        self._products = products
        return items

    def create(self, data):
        items = data.pop("items")
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            data["user"] = request.user
        order = Order.objects.create(**data)
        total = 0
        for i in items:
            p = self._products[i["product"]]
            OrderItem.objects.create(order=order, product=p, name=p.name, unit_price=p.price, quantity=i["quantity"])
            total += p.price * i["quantity"]
        order.total = total  # computed server-side, never trusted from the client
        order.save(update_fields=["total"])
        return order


class OrderOut(serializers.ModelSerializer):
    items = OrderItemOut(many=True)
    status_label = serializers.CharField(source="get_status_display")
    payment_label = serializers.CharField(source="get_payment_status_display")

    class Meta:
        model = Order
        fields = ("reference", "created_at", "status", "status_label", "payment_status", "payment_label", "total", "items", "customer_name", "phone", "address", "city")


class EnquirySerializer(serializers.ModelSerializer):
    product = serializers.SlugRelatedField(slug_field="slug", queryset=Product.objects.filter(is_active=True))

    class Meta:
        model = Enquiry
        fields = ("product", "name", "email", "phone", "preferred_date", "message")

    def validate_product(self, p):
        if p.category.sale_mode != "enquire":
            raise serializers.ValidationError("This product can be ordered online.")
        return p

    def create(self, data):
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            data["user"] = request.user
        data["product_name"] = data["product"].name
        return super().create(data)


# ------------------------------------------------------------------ accounts
class MeSerializer(serializers.Serializer):
    email = serializers.EmailField(read_only=True)
    name = serializers.CharField(source="first_name", max_length=150, allow_blank=True, required=False)
    phone = serializers.CharField(source="profile.phone", max_length=40, allow_blank=True, required=False)
    address = serializers.CharField(source="profile.address", allow_blank=True, required=False)
    city = serializers.CharField(source="profile.city", max_length=80, allow_blank=True, required=False)

    def update(self, user, data):
        profile_data = data.pop("profile", {})
        if "first_name" in data:
            user.first_name = data["first_name"]
            user.save(update_fields=["first_name"])
        profile, _ = CustomerProfile.objects.get_or_create(user=user)
        for k, v in profile_data.items():
            setattr(profile, k, v)
        profile.save()
        return user
