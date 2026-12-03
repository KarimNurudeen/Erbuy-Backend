from django.urls import path

from . import views

urlpatterns = [
    path("products/", views.ProductList.as_view()),
    path("products/<slug:slug>/", views.ProductDetail.as_view()),
    path("products/<slug:slug>/related/", views.RelatedProducts.as_view()),
    path("categories/", views.CategoryList.as_view()),
    path("catalog/", views.CatalogGroups.as_view()),
    path("brands/", views.BrandList.as_view()),
    path("banners/", views.BannerList.as_view()),
    path("articles/", views.ArticleList.as_view()),
    path("articles/<slug:slug>/", views.ArticleDetail.as_view()),
    path("contact/", views.ContactCreate.as_view()),
    path("subscribe/", views.SubscribeCreate.as_view()),
    path("orders/", views.OrderCreate.as_view()),
    path("orders/track/", views.OrderTrack.as_view()),
]
