"""Eritbuy backend settings.

Everything that differs between your laptop and the live server comes from environment
variables — see backend/.env.example. With no variables set it runs in local dev mode.
"""
import os
from pathlib import Path

import dj_database_url
from django.templatetags.static import static
from datetime import timedelta

from django.urls import reverse_lazy

BASE_DIR = Path(__file__).resolve().parent.parent


def env_list(name, default=""):
    return [v.strip() for v in os.environ.get(name, default).split(",") if v.strip()]


DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-insecure-key-change-me")
if not DEBUG and SECRET_KEY.startswith("dev-only"):
    raise RuntimeError("Set DJANGO_SECRET_KEY before running with DJANGO_DEBUG=0")

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")

# Where the React storefront lives — used for "View on site" links in the admin.
FRONTEND_URL = os.environ.get("FRONTEND_URL", "http://localhost:5173")

INSTALLED_APPS = [
    "unfold",
    "corsheaders",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "shop",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# SQLite locally; set DATABASE_URL (e.g. postgres://…) on the server.
DATABASES = {
    "default": dj_database_url.config(default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}", conn_max_age=600)
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Africa/Accra"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage" if not DEBUG
                    else "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
MEDIA_URL = "/media/"
MEDIA_ROOT = Path(os.environ.get("MEDIA_ROOT", BASE_DIR / "media"))
# Serve uploaded photos from Django itself. Fine for a small shop; switch off if you put
# media behind a CDN / object storage.
SERVE_MEDIA = os.environ.get("SERVE_MEDIA", "1") == "1"
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LOGIN_URL = "admin:login"
LOGIN_REDIRECT_URL = "admin:index"

# --- storefront ↔ API -------------------------------------------------------
CORS_ALLOWED_ORIGINS = env_list("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173")
CORS_URLS_REGEX = r"^/api/.*$"
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS")

if not DEBUG:
    # behind the host's HTTPS proxy (Render, Railway, Fly, nginx…)
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = os.environ.get("SECURE_SSL_REDIRECT", "1") == "1"
    SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30
    SECURE_CONTENT_TYPE_NOSNIFF = True

REST_FRAMEWORK = {
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    # Customers sign in with an emailed code and get JWTs; no cookies, so no CSRF on the API.
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework_simplejwt.authentication.JWTAuthentication"],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 12,
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.AnonRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {"anon": "300/min", "login_code": "10/hour", "login_verify": "30/hour"},
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=30),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=30),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
}

# --- store and email (Resend) ---------------------------------------------------
STORE_NAME = "Eritbuy"
STORE_NOTIFY_EMAIL = os.environ.get("STORE_NOTIFY_EMAIL", "")  # staff inbox for new orders and enquiries
LOGIN_CODE_MINUTES = 10

DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "Eritbuy <onboarding@resend.dev>")
RESEND_API_KEY = os.environ.get("RESEND_API_KEY", "")
if RESEND_API_KEY:
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_HOST, EMAIL_PORT, EMAIL_USE_SSL = "smtp.resend.com", 465, True
    EMAIL_HOST_USER, EMAIL_HOST_PASSWORD = "resend", RESEND_API_KEY
    EMAIL_TIMEOUT = 15
else:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"  # prints emails (and sign-in codes) to the log

LOGGING = {
    "version": 1,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "WARNING"},
}

# --- admin (Unfold) ----------------------------------------------------------
UNFOLD = {
    "SITE_TITLE": "Eritbuy Admin",
    "SITE_HEADER": "Eritbuy",
    "SITE_SUBHEADER": "Store admin",
    "SITE_URL": FRONTEND_URL,
    "SITE_SYMBOL": "storefront",
    "SITE_FAVICONS": [{"rel": "icon", "type": "image/svg+xml", "href": lambda request: static("eritbuy/favicon.svg")}],
    "SHOW_HISTORY": True,
    "SHOW_VIEW_ON_SITE": True,
    "SHOW_LANGUAGES": False,
    "SHOW_BACK_BUTTON": True,
    "ENVIRONMENT": "shop.dashboard.environment",
    "DASHBOARD_CALLBACK": "shop.dashboard.dashboard",
    "LOGIN": {"redirect_after": lambda request: reverse_lazy("admin:index")},
    "COLORS": {
        "primary": {
            "50": "#fafafa", "100": "#f4f4f5", "200": "#e4e4e7", "300": "#d4d4d8", "400": "#a1a1aa",
            "500": "#52525b", "600": "#18181b", "700": "#18181b", "800": "#09090b", "900": "#09090b", "950": "#000000",
        },
    },
    "SIDEBAR": {
        "show_search": True,
        "show_all_applications": False,
        "navigation": [
            {
                "items": [
                    {"title": "Dashboard", "icon": "space_dashboard", "link": reverse_lazy("admin:index")},
                ],
            },
            {
                "title": "Sales",
                "items": [
                    {"title": "Orders", "icon": "receipt_long", "link": reverse_lazy("admin:shop_order_changelist"),
                     "badge": "shop.dashboard.badge_new_orders"},
                    {"title": "Car enquiries", "icon": "directions_car", "link": reverse_lazy("admin:shop_enquiry_changelist"),
                     "badge": "shop.dashboard.badge_new_enquiries"},
                    {"title": "Customers", "icon": "person", "link": reverse_lazy("admin:shop_customer_changelist")},
                    {"title": "Contact messages", "icon": "mail", "link": reverse_lazy("admin:shop_contactmessage_changelist"),
                     "badge": "shop.dashboard.badge_unreplied"},
                    {"title": "Newsletter subscribers", "icon": "group", "link": reverse_lazy("admin:shop_subscriber_changelist")},
                ],
            },
            {
                "title": "Catalogue",
                "items": [
                    {"title": "Products", "icon": "laptop_mac", "link": reverse_lazy("admin:shop_product_changelist")},
                    {"title": "Categories", "icon": "category", "link": reverse_lazy("admin:shop_category_changelist")},
                    {"title": "Departments", "icon": "folder", "link": reverse_lazy("admin:shop_group_changelist")},
                    {"title": "Brands", "icon": "verified", "link": reverse_lazy("admin:shop_brand_changelist")},
                ],
            },
            {
                "title": "Website content",
                "items": [
                    {"title": "Home page slides", "icon": "view_carousel", "link": reverse_lazy("admin:shop_banner_changelist")},
                    {"title": "Articles", "icon": "article", "link": reverse_lazy("admin:shop_article_changelist")},
                ],
            },
            {
                "title": "Team",
                "items": [
                    {"title": "Staff accounts", "icon": "badge", "link": reverse_lazy("admin:auth_user_changelist"),
                     "permission": lambda request: request.user.is_superuser},
                ],
            },
        ],
    },
}
