"""Eritbuy demo catalogue for development.

Prices and stock are PLACEHOLDERS — replace them with your real catalogue in the admin
before launch. Photos are Unsplash images (free for commercial use, no attribution
required); product photos are only attached where the photo shows that brand. Car and iMac photos
and car-maker logos are from Wikimedia Commons (public domain / CC0).
"""
from decimal import Decimal as D
from pathlib import Path

from django.core.files import File
from django.core.management.base import BaseCommand

from shop.models import Article, Banner, Brand, Category, Group, Product, ProductImage

ASSETS = Path(__file__).resolve().parents[3] / "seed_assets"

# department -> [(category, icon, sale_mode)]
GROUPS = {
    "Laptops": [("Laptops", "laptop", "buy"), ("MacBooks", "laptop", "buy"), ("Gaming Laptops", "laptop", "buy")],
    "Desktops": [("Desktops & All-in-Ones", "desktop", "buy"), ("Monitors", "monitor", "buy")],
    "Phones": [("Smartphones", "phone", "buy"), ("Tablets", "tablet", "buy"), ("Smartwatches", "watch", "buy")],
    "Cars": [("SUVs", "car", "enquire"), ("Sedans", "car", "enquire")],
    "Accessories": [("Keyboards & Mice", "keyboard", "buy"), ("Headphones", "headphones", "buy"), ("Earbuds", "earbuds", "buy"),
                    ("Speakers", "speaker", "buy"), ("Chargers & Cables", "charger", "buy")],
}
BRANDS = ["Apple", "Samsung", "HP", "Dell", "Lenovo", "ASUS", "Acer", "Microsoft", "Logitech",
          "Anker", "JBL", "Sony", "Xiaomi", "Tecno", "Toyota", "Honda", "Hyundai", "Kia", "Mercedes-Benz"]

CAR = "Foreign used. Viewing by appointment — enquire to book a time. Payment is agreed and made in person."

# name, category, brand, price, featured, photo (only when the photo shows this brand), specs
P = [
    ("HP EliteBook 840 G8 Core i7 16GB 512GB SSD", "Laptops", "HP", 9490, True, "hp-elitebook.jpg",
     {"Processor": "Intel Core i7-1165G7", "RAM": "16GB DDR4", "Storage": "512GB SSD", "Display": '14" FHD', "OS": "Windows 11 Pro"}),
    ("Dell Latitude 7420 Core i7 16GB 512GB SSD", "Laptops", "Dell", 10250, True, "../categories/laptops.jpg",
     {"Processor": "Intel Core i7-1185G7", "RAM": "16GB", "Storage": "512GB SSD", "Display": '14" FHD', "OS": "Windows 11 Pro"}),
    ("Dell XPS 13 Core i7 16GB 512GB SSD", "Laptops", "Dell", 14900, False, "dell-xps.jpg",
     {"Processor": "Intel Core i7", "RAM": "16GB LPDDR5", "Storage": "512GB SSD", "Display": '13.4" FHD+'}),
    ("Lenovo ThinkPad E14 Core i5 16GB 512GB SSD", "Laptops", "Lenovo", 8990, False, None,
     {"Processor": "Intel Core i5-1335U", "RAM": "16GB", "Storage": "512GB SSD", "Display": '14" WUXGA'}),
    ("Acer Aspire 5 Core i5 8GB 512GB SSD", "Laptops", "Acer", 7490, False, None,
     {"Processor": "Intel Core i5-1235U", "RAM": "8GB", "Storage": "512GB SSD", "Display": '15.6" FHD'}),
    ("Microsoft Surface Laptop 5 Core i7 16GB 512GB", "Laptops", "Microsoft", 21500, False, None,
     {"Processor": "Intel Core i7-1255U", "RAM": "16GB", "Storage": "512GB SSD", "Display": '13.5" PixelSense'}),
    ("Apple MacBook Air 13 M3 8GB 256GB", "MacBooks", "Apple", 17990, True, "../categories/macbooks.jpg",
     {"Chip": "Apple M3", "RAM": "8GB", "Storage": "256GB SSD", "Display": '13.6" Liquid Retina'}),
    ("Apple MacBook Pro 14 M3 Pro 18GB 512GB", "MacBooks", "Apple", 31900, False, "macbook-pro.jpg",
     {"Chip": "Apple M3 Pro", "RAM": "18GB", "Storage": "512GB SSD", "Display": '14.2" Liquid Retina XDR'}),
    ("ASUS ROG Strix G16 Core i9 RTX 4060 16GB 1TB", "Gaming Laptops", "ASUS", 27990, False, None,
     {"Processor": "Intel Core i9-13980HX", "GPU": "RTX 4060 8GB", "RAM": "16GB DDR5", "Storage": "1TB SSD", "Display": '16" 165Hz'}),
    ("Lenovo Legion 5 Ryzen 7 RTX 4050 16GB 512GB", "Gaming Laptops", "Lenovo", 19990, False, None,
     {"Processor": "Ryzen 7 7840HS", "GPU": "RTX 4050 6GB", "RAM": "16GB", "Storage": "512GB SSD"}),
    ("Samsung 27 inch QHD Monitor", "Monitors", "Samsung", 3890, False, None,
     {"Size": '27"', "Resolution": "2560x1440", "Refresh": "75Hz"}),
    ("Logitech MX Keys S Wireless Keyboard", "Keyboards & Mice", "Logitech", 1890, False, None,
     {"Connectivity": "Bluetooth / Logi Bolt", "Layout": "Full size"}),
    ("Logitech MX Master 3S Wireless Mouse", "Keyboards & Mice", "Logitech", 1650, False, None,
     {"DPI": "8000", "Connectivity": "Bluetooth / Logi Bolt"}),
    ("Apple iPhone 15 Pro 256GB", "Smartphones", "Apple", 17500, True, "iphone.jpg",
     {"Storage": "256GB", "Display": '6.1" OLED', "Chip": "A17 Pro"}),
    ("Samsung Galaxy S24 256GB", "Smartphones", "Samsung", 12900, True, "../categories/smartphones.jpg",
     {"Storage": "256GB", "Display": '6.2" AMOLED', "RAM": "8GB"}),
    ("Xiaomi Redmi Note 13 Pro 256GB", "Smartphones", "Xiaomi", 3290, False, "xiaomi.jpg",
     {"Storage": "256GB", "RAM": "8GB"}),
    ("Tecno Spark 20 Pro 256GB", "Smartphones", "Tecno", 1890, False, None,
     {"Storage": "256GB", "RAM": "8GB"}),
    ("Apple iPad 10th Gen 64GB Wi-Fi", "Tablets", "Apple", 6490, False, "../categories/tablets.jpg",
     {"Storage": "64GB", "Display": '10.9" Liquid Retina'}),
    ("Apple Watch Series 9 GPS 41mm", "Smartwatches", "Apple", 5490, False, "../categories/smartwatches.jpg",
     {"Case": "41mm Aluminium"}),
    ("Apple AirPods Pro (2nd generation)", "Earbuds", "Apple", 3490, True, "../categories/earbuds.jpg",
     {"Noise cancelling": "Active", "Charging": "USB-C / MagSafe"}),
    ("Sony WH-1000XM5 Wireless Headphones", "Headphones", "Sony", 4990, False, None,
     {"Noise cancelling": "Active", "Battery": "Up to 30h"}),
    ("JBL Flip 6 Portable Bluetooth Speaker", "Speakers", "JBL", 1590, False, "../categories/speakers.jpg",
     {"Battery": "Up to 12h", "Rating": "IP67"}),
    ("Apple 20W USB-C Power Adapter", "Chargers & Cables", "Apple", 420, False, "../categories/chargers-cables.jpg",
     {"Output": "20W"}),
    ("Anker 735 GaN 65W 3-Port Charger", "Chargers & Cables", "Anker", 590, False, None,
     {"Output": "65W", "Ports": "2x USB-C, 1x USB-A"}),
    ("Anker 737 Power Bank 24000mAh", "Chargers & Cables", "Anker", 1690, False, None,
     {"Capacity": "24000mAh", "Output": "140W"}),
    # desktops
    ("Apple iMac 24 M4 16GB 256GB", "Desktops & All-in-Ones", "Apple", 22900, True, "imac.jpg",
     {"Chip": "Apple M4", "RAM": "16GB", "Storage": "256GB SSD", "Display": '24" 4.5K Retina'}),
    ("HP All-in-One 24 Core i5 16GB 512GB", "Desktops & All-in-Ones", "HP", 9900, False, None,
     {"Processor": "Intel Core i5", "RAM": "16GB", "Storage": "512GB SSD", "Display": '23.8" FHD'}),
    ("Dell OptiPlex Tower Core i7 16GB 512GB", "Desktops & All-in-Ones", "Dell", 10900, False, None,
     {"Processor": "Intel Core i7", "RAM": "16GB", "Storage": "512GB SSD", "Form factor": "Tower", "OS": "Windows 11 Pro"}),
    ("Lenovo ThinkCentre Tiny Core i5 8GB 256GB", "Desktops & All-in-Ones", "Lenovo", 6900, False, None,
     {"Processor": "Intel Core i5", "RAM": "8GB", "Storage": "256GB SSD", "Form factor": "Tiny (1L)"}),
    # cars — sold by enquiry, paid in person
    ("Toyota RAV4 2021", "SUVs", "Toyota", 420000, True, "../cars/toyota-rav4.jpg",
     {"Year": "2021", "Mileage": "48,000 km", "Transmission": "Automatic", "Fuel": "Petrol", "Engine": "2.5L", "Drive": "AWD"}),
    ("Honda CR-V 2020", "SUVs", "Honda", 365000, False, "../cars/honda-crv.jpg",
     {"Year": "2020", "Mileage": "62,000 km", "Transmission": "Automatic (CVT)", "Fuel": "Petrol", "Engine": "1.5L Turbo"}),
    ("Hyundai Tucson 2022", "SUVs", "Hyundai", 398000, True, "../cars/hyundai-tucson.jpg",
     {"Year": "2022", "Mileage": "35,000 km", "Transmission": "Automatic", "Fuel": "Petrol", "Engine": "2.5L"}),
    ("Kia Sorento 2017", "SUVs", "Kia", 255000, False, "../cars/kia-sorento.jpg",
     {"Year": "2017", "Mileage": "91,000 km", "Transmission": "Automatic", "Fuel": "Diesel", "Engine": "2.2L CRDi", "Seats": "7"}),
    ("Toyota Corolla 2019", "Sedans", "Toyota", 215000, False, None,
     {"Year": "2019", "Mileage": "74,000 km", "Transmission": "Automatic", "Fuel": "Petrol", "Engine": "1.8L"}),
    ("Mercedes-Benz C300 2018", "Sedans", "Mercedes-Benz", 330000, False, None,
     {"Year": "2018", "Mileage": "68,000 km", "Transmission": "Automatic", "Fuel": "Petrol", "Engine": "2.0L Turbo"}),
]

BANNERS = [
    ("Now open", "Laptops for work, study and play", "HP, Dell, Lenovo and MacBook — choose your specs and we'll confirm everything with you by phone.", "Shop laptops", "/categories/laptops", "laptop.jpg", "left"),
    ("Phones & wearables", "The latest smartphones", "iPhone, Samsung Galaxy, Xiaomi and more.", "Shop phones", "/categories/smartphones", "phone.jpg", "left"),
    ("Cars", "Find your next car", "Toyota, Honda, Hyundai, Kia and Mercedes-Benz. Enquire online and view in person before you pay.", "Browse cars", "/shop/cars", "../cars/toyota-rav4.jpg", "left"),
    ("Simple ordering", "Order online. We call to confirm.", "No payment online — our team confirms your order, payment and delivery with you personally.", "How it works", "/#how-it-works", "workspace.jpg", "left"),
]

ARTICLES = [
    ("How to choose the right laptop", "Processor, RAM, storage — what actually matters for students, creatives and business users.",
     "Buying a laptop is easier when you start from how you will use it.\n\nFor everyday work and study, a Core i5 or Ryzen 5 with 16GB of RAM and a 512GB SSD is a comfortable baseline. Creative work benefits from a dedicated GPU or Apple's M-series chips. For gaming, look for a high refresh-rate display and good cooling.\n\nNot sure? Send us an order request with how you plan to use it and we'll recommend the right specs when we call.",
     "Buying guide", "choose-laptop.jpg"),
    ("What to look for in wireless headphones", "Noise cancelling, battery life and comfort — how to compare.",
     "Active noise cancelling makes the biggest difference on commutes and in open offices. Battery life matters if you travel, and comfort matters more than most spec sheets suggest.\n\nIf you use an iPhone, AirPods integrate seamlessly; on Android, look for codecs like LDAC or aptX.",
     "Audio", "headphones.jpg"),
    ("Setting up a productive home workspace", "The laptop is only half of it — monitors, keyboards and chargers that help.",
     "An external monitor at eye level, a comfortable keyboard and mouse, and one good multi-port charger can transform how you work from home.\n\nStart with the laptop you have, then add the piece that fixes your biggest frustration first.",
     "Workspace", "workspace.jpg"),
]


def attach(field, path):
    with open(path, "rb") as f:
        field.save(path.name, File(f), save=True)


class Command(BaseCommand):
    help = "Populate the store with demo data (idempotent). Prices are placeholders."

    def handle(self, *a, **k):
        cats = {}
        for gi, (g, items) in enumerate(GROUPS.items()):
            grp, _ = Group.objects.get_or_create(name=g, defaults={"order": gi})
            for ci, (name, icon, mode) in enumerate(items):
                c, _ = Category.objects.get_or_create(name=name, defaults={"group": grp, "icon": icon, "order": ci, "sale_mode": mode})
                img = ASSETS / "categories" / f"{c.slug}.jpg"
                if not c.image and img.exists():
                    attach(c.image, img)
                cats[name] = c

        brands = {}
        for n in BRANDS:
            b, _ = Brand.objects.get_or_create(name=n)
            logo = ASSETS / "brands" / f"{b.slug}.svg"
            if not b.logo and logo.exists():
                attach(b.logo, logo)
            brands[n] = b

        for name, cat, brand, price, featured, photo, specs in P:
            p, created = Product.objects.get_or_create(name=name, defaults=dict(
                category=cats[cat], brand=brands[brand], price=D(price), is_featured=featured, specs=specs,
                description=f"{name}. {CAR}" if cats[cat].sale_mode == "enquire" else
                f"{name}. Brand new and sealed. Need different specs? Add them to your order notes and we'll confirm availability.",
                stock=1 if cats[cat].sale_mode == "enquire" else 10,
            ))
            if created and photo:
                ProductImage.objects.create(product=p, image=File(open(ASSETS / "products" / photo, "rb"), name=Path(photo).name))

        for i, (eb, t, st, bt, link, img, align) in enumerate(BANNERS):
            b, created = Banner.objects.get_or_create(title=t, defaults=dict(eyebrow=eb, subtitle=st, button_text=bt, link=link, align=align, order=i))
            if created:
                attach(b.image, ASSETS / "banners" / img)

        for t, ex, body, tag, img in ARTICLES:
            art, created = Article.objects.get_or_create(title=t, defaults=dict(excerpt=ex, body=body, tag=tag))
            if created:
                attach(art.image, ASSETS / "articles" / img)

        self.stdout.write(self.style.SUCCESS(
            f"Seeded {Product.objects.count()} products, {Category.objects.count()} categories, {Brand.objects.count()} brands"))
