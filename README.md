# Erbuy — Backend

Django backend for Erbuy: a public REST API for the storefront and an Unfold admin for the team to manage
the catalogue, website content, order requests and customer messages.

Storefront: [Erbuy-frontend](https://github.com/KarimNurudeen/Erbuy-frontend)

## Stack
Python 3.12 · Django 6.1 · Django REST Framework · django-unfold · WhiteNoise · Gunicorn

## Getting started
```bash
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed               # optional demo catalogue — prices are placeholders
python manage.py createsuperuser
python manage.py runserver          # admin at http://localhost:8000/admin
```

Run the tests with `python manage.py test shop`.

## API
| Endpoint                                   | Description                               |
|--------------------------------------------|-------------------------------------------|
| `GET  /api/products/`                      | List products. Filters: `category`, `brand`, `group`, `q`, `featured`, `min_price`, `max_price`, `sort` |
| `GET  /api/products/<slug>/`               | Product detail                            |
| `GET  /api/products/<slug>/related/`       | Products in the same category             |
| `GET  /api/categories/` · `/api/catalog/`  | Categories, and categories grouped        |
| `GET  /api/brands/` · `/api/banners/`      | Brands, home page slides                  |
| `GET  /api/articles/` · `/api/articles/<slug>/` | Articles                             |
| `POST /api/orders/`                        | Create an order request (total is calculated on the server) |
| `GET  /api/orders/track/?reference=&email=`| Order status for the customer             |
| `POST /api/contact/` · `/api/subscribe/`   | Contact form, newsletter sign-up          |

## Admin
The dashboard shows new requests, orders in progress, unreplied messages and low stock. The sidebar is
limited to what the shop uses: order requests, contact messages, subscribers, products, categories,
brands, home page slides, articles and staff accounts. Orders can be moved through
*New request → Confirmed → Paid → Shipped → Delivered* in bulk from the order list.

## Configuration
Copy the variables from `.env.example` into your host's environment.

| Variable               | Purpose                                                    |
|------------------------|------------------------------------------------------------|
| `DJANGO_DEBUG`         | `0` in production                                          |
| `DJANGO_SECRET_KEY`    | Long random string (required when `DJANGO_DEBUG=0`)        |
| `DJANGO_ALLOWED_HOSTS` | Backend domain(s), comma-separated                         |
| `CORS_ORIGINS`         | Storefront address(es) allowed to call the API             |
| `FRONTEND_URL`         | Storefront address, used for "View on site" links          |
| `CSRF_TRUSTED_ORIGINS` | Backend's own `https://` address, for admin login          |
| `DATABASE_URL`         | Optional Postgres connection string (SQLite by default)    |
| `MEDIA_ROOT`           | Optional path for uploaded photos — use a persistent disk  |

## Deployment
```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py collectstatic --noinput
gunicorn config.wsgi --bind 0.0.0.0:$PORT
```
Static files are served by WhiteNoise. Uploaded photos are served by Django (`SERVE_MEDIA=1`, the default);
switch this off if you move media to object storage.
