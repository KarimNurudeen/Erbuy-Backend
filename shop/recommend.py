"""Product recommendations.

The built-in engine needs no external service and works with little data:
  similar       same department/category/brand, close in price
  also_bought   products bought in the same orders, then viewed by the same visitors (empty until there is history)
  for_visitor   categories and brands this visitor or customer looks at and buys
  popular       most viewed and bought recently

To move to a hosted engine (e.g. Recombee) later, implement the same four methods in a new class and
return it from engine() when settings.RECOMMENDER names it.
"""
from collections import Counter
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db.models import Count, Sum
from django.utils import timezone

from .models import OrderItem, Product, ProductView, WishlistItem


def _active():
    return Product.objects.filter(is_active=True).select_related("brand", "category", "category__group").prefetch_related("images")


def _ordered(ids, limit, exclude=()):
    ids = [i for i in dict.fromkeys(ids) if i not in exclude][:limit]
    found = {p.id: p for p in _active().filter(id__in=ids)}
    return [found[i] for i in ids if i in found]


class BuiltinRecommender:
    def similar(self, product, limit=4):
        pool = _active().filter(category__group=product.category.group).exclude(id=product.id) if product.category.group_id \
            else _active().filter(category=product.category).exclude(id=product.id)
        price = product.price or Decimal(1)

        def score(p):
            s = 3.0 if p.category_id == product.category_id else 0.0
            s += 1.5 if p.brand_id and p.brand_id == product.brand_id else 0.0
            s += max(0.0, 1.0 - float(abs(p.price - price) / max(price, p.price, Decimal(1))))
            return s
        return sorted(pool, key=score, reverse=True)[:limit]

    def also_bought(self, product, limit=4):
        counts = Counter()
        orders = OrderItem.objects.filter(product=product).values("order_id")
        for row in OrderItem.objects.filter(order_id__in=orders).exclude(product=product).values("product_id").annotate(n=Sum("quantity")):
            counts[row["product_id"]] += 3 * row["n"]
        visitors = ProductView.objects.filter(product=product).values("visitor").distinct()[:500]
        for row in ProductView.objects.filter(visitor__in=visitors).exclude(product=product).values("product_id").annotate(n=Count("visitor", distinct=True)):
            counts[row["product_id"]] += row["n"]
        # only real shopper behaviour here; the storefront shows "similar items" separately
        return _ordered([pid for pid, _ in counts.most_common(limit * 2)], limit)

    def for_visitor(self, user=None, visitor="", limit=8):
        views = ProductView.objects.filter(user=user) if user else ProductView.objects.filter(visitor=visitor) if visitor else ProductView.objects.none()
        seen = list(views.order_by("-created_at").values_list("product_id", flat=True)[:30])
        signals = Counter({pid: 1 for pid in seen})
        if user:
            for pid in OrderItem.objects.filter(order__user=user).values_list("product_id", flat=True):
                signals[pid] += 3
            for pid in WishlistItem.objects.filter(user=user).values_list("product_id", flat=True):
                signals[pid] += 2
        if not signals:
            return self.popular(limit)
        cats, brands = Counter(), Counter()
        for p in Product.objects.filter(id__in=signals):
            cats[p.category_id] += signals[p.id]
            if p.brand_id:
                brands[p.brand_id] += signals[p.id]
        popularity = self._popularity()
        candidates = _active().exclude(id__in=signals)
        ranked = sorted(candidates, key=lambda p: 2 * cats[p.category_id] + brands[p.brand_id] + 0.1 * popularity[p.id], reverse=True)
        picks = [p for p in ranked if cats[p.category_id] or brands[p.brand_id]][:limit]
        if len(picks) < limit:
            picks += [p for p in self.popular(limit * 2) if p not in picks and p.id not in signals][: limit - len(picks)]
        return picks

    def popular(self, limit=8):
        popularity = self._popularity()
        if not popularity:
            return list(_active().order_by("-is_featured", "-created_at")[:limit])
        picks = _ordered([pid for pid, _ in popularity.most_common(limit)], limit)
        if len(picks) < limit:
            picks += [p for p in _active().order_by("-is_featured", "-created_at")[: limit * 2] if p not in picks][: limit - len(picks)]
        return picks

    def _popularity(self):
        since = timezone.now() - timedelta(days=30)
        c = Counter()
        for row in ProductView.objects.filter(created_at__gte=since).values("product_id").annotate(n=Count("id")):
            c[row["product_id"]] += row["n"]
        for row in OrderItem.objects.filter(order__created_at__gte=since).values("product_id").annotate(n=Sum("quantity")):
            if row["product_id"]:
                c[row["product_id"]] += 5 * row["n"]
        return c


def engine():
    return BuiltinRecommender()
