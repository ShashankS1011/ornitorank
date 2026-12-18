"""Ornito Catalog Intelligence configuration."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(os.environ.get("ORNITO_HOME", Path.cwd() / ".ornito"))
DB_PATH = ROOT / "ornito.db"
OUT_DIR = ROOT / "out"

CONTACT = os.environ.get("ORNITO_CONTACT", "hello@ornitorank.me")
USER_AGENT = f"OrnitoBot/1.0 (+https://ornitorank.me/bot ; mailto:{CONTACT})"
ROBOTS_TOKEN = "OrnitoBot"

GLOBAL_MIN_INTERVAL_S = 1.2
HOST_MIN_INTERVAL_S = 2.5
REQUEST_TIMEOUT_S = 15
MAX_BYTES = 2_500_000
BLOCK_COOLDOWN_H = 72

MAX_PDP_SAMPLES = 3
MIN_SAMPLES_FOR_CLAIM = 2
CONFIRM_AFTER_HOURS = float(os.environ.get("ORNITO_CONFIRM_HOURS", "20"))
RESCAN_CONFIRMED_DAYS = 14
RESCAN_PENDING_HOURS = 24
RESCAN_NO_PDP_DAYS = 3

FINDING_WEIGHTS = {
    "NO_PRODUCT_JSONLD": 4,
    "PRICE_CONFLICT": 4,
    "VARIANT_GAP": 3,
    "GTIN_MISSING": 3,
    "INVALID_GTIN": 3,
    "SHIPPING_SCHEMA_MISSING": 2,
    "RETURN_POLICY_SCHEMA_MISSING": 2,
    "BRAND_MISSING": 1,
    "SKU_BLANK": 1,
    "IMAGE_URL_BAD": 1,
}

ENABLE_PLAYWRIGHT_FALLBACK = os.environ.get("ORNITO_PLAYWRIGHT_FALLBACK", "1") == "1"
PLAYWRIGHT_TIMEOUT_MS = int(os.environ.get("ORNITO_PLAYWRIGHT_TIMEOUT_MS", "15000"))
ENABLE_UCP_CHECK = os.environ.get("ORNITO_UCP_CHECK", "1") == "1"
