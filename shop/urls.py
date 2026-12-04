from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from . import views

urlpatterns = [
    # catalogue
    path("products/", views.ProductList.as_view()),
    path("products/<slug:slug>/", views.ProductDetail.as_view()),
    path("products/<slug:slug>/related/", views.RelatedProducts.as_view()),
    path("categories/", views.CategoryList.as_view()),
    path("catalog/", views.CatalogGroups.as_view()),
    path("brands/", views.BrandList.as_view()),
    path("banners/", views.BannerList.as_view()),
    path("articles/", views.ArticleList.as_view()),
    path("articles/<slug:slug>/", views.ArticleDetail.as_view()),
    # recommendations
    path("recommendations/", views.Recommendations.as_view()),
    path("events/view/", views.TrackView.as_view()),
    # forms
    path("contact/", views.ContactCreate.as_view()),
    path("subscribe/", views.SubscribeCreate.as_view()),
    path("enquiries/", views.EnquiryCreate.as_view()),
    # orders
    path("orders/", views.OrderCreate.as_view()),
    path("orders/track/", views.OrderTrack.as_view()),
    # accounts (passwordless)
    path("auth/request-code/", views.RequestCode.as_view()),
    path("auth/verify-code/", views.VerifyCode.as_view()),
    path("auth/refresh/", TokenRefreshView.as_view()),
    path("auth/logout/", views.Logout.as_view()),
    path("auth/me/", views.Me.as_view()),
    path("account/orders/", views.MyOrders.as_view()),
    path("account/wishlist/", views.Wishlist.as_view()),
    path("account/wishlist/<int:product_id>/", views.WishlistRemove.as_view()),
]
