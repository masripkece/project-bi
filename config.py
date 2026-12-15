"""Konfigurasi aplikasi Market Basket Analysis BI Dashboard."""

import os


class Config:
    """Konfigurasi dasar yang membaca environment variable untuk production dan lokal."""

    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    SECRET_KEY = os.environ.get("SECRET_KEY", "mba-bi-dashboard-dev-secret-key-change-in-prod")
    DATA_DIR = os.environ.get("DATA_DIR", os.path.join(BASE_DIR, "data"))

    PRODUCTS_CSV = os.environ.get("PRODUCTS_CSV", os.path.join(DATA_DIR, "products.csv"))
    FREQUENT_ITEMSETS_CSV = os.environ.get(
        "FREQUENT_ITEMSETS_CSV", os.path.join(DATA_DIR, "frequent_itemsets.csv")
    )
    ASSOCIATION_RULES_CSV = os.environ.get(
        "ASSOCIATION_RULES_CSV", os.path.join(DATA_DIR, "association_rules.csv")
    )

    MAX_CONTENT_LENGTH = int(os.environ.get("MAX_UPLOAD_MB", "50")) * 1024 * 1024
    DEFAULT_MIN_SUPPORT = float(os.environ.get("DEFAULT_MIN_SUPPORT", "0.02"))
    DEFAULT_MIN_CONFIDENCE = float(os.environ.get("DEFAULT_MIN_CONFIDENCE", "0.35"))
    DEBUG = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    PORT = int(os.environ.get("PORT", "5000"))
