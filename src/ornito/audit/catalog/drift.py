"""Schema & Catalog Drift Monitoring Module (Adapted from MIT `claude-seo-ref/scripts/drift_*.py`).

Stores known-good PDP structured data baselines in SQLite and detects regressions over time:
  - `SCHEMA_REMOVED` (ERROR): Product/ProductGroup JSON-LD completely disappeared after theme update.
  - `VARIANTS_DROPPED` (ERROR): Variant count in JSON-LD decreased compared to baseline.
  - `GTIN_REMOVED` (ERROR): Previously present GTIN disappeared from JSON-LD.
  - `SHIPPING_OR_RETURN_REMOVED` (WARNING): `shippingDetails` or `hasMerchantReturnPolicy` disappeared.
  - `PRICE_DRIFT` (INFORMATION): Offer price changed.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from typing import Any

from .models import Severity, ValidationFinding, utc_now_iso
from .normalizers import normalize_url
from .pipeline import analyze_pdp

DRIFT_SCHEMA = """
CREATE TABLE IF NOT EXISTS pdp_baselines(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  url TEXT NOT NULL,
  url_hash TEXT NOT NULL,
  captured_at TEXT NOT NULL,
  platform TEXT,
  has_jsonld INTEGER,
  variant_count INTEGER,
  has_gtin INTEGER,
  has_shipping INTEGER,
  has_return_policy INTEGER,
  price REAL,
  currency TEXT,
  schema_sha256 TEXT,
  schema_json TEXT
);
CREATE INDEX IF NOT EXISTS idx_baseline_url_hash ON pdp_baselines(url_hash);
"""


def _url_hash(url: str) -> str:
    norm = normalize_url(url) or url
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]


def ensure_drift_tables(con: sqlite3.Connection) -> None:
    con.executescript(DRIFT_SCHEMA)


def capture_baseline(con: sqlite3.Connection, html: str, url: str, *, shopify_product_json: dict | None = None) -> dict[str, Any]:
    """Capture a baseline snapshot of a PDP's structured data state."""
    ensure_drift_tables(con)
    report = analyze_pdp(html, url, shopify_product_json=shopify_product_json)
    ent = report.entity
    norm = ent.canonical_url
    uhash = _url_hash(norm)

    has_ld = int(bool(ent.jsonld_fields) or ent.jsonld_variant_count > 0)
    var_c = ent.jsonld_variant_count
    has_gtin = int("gtin" in ent.jsonld_fields)
    has_ship = int("shipping_details" in ent.jsonld_fields)
    has_ret = int("return_policy" in ent.jsonld_fields)
    price_val = float(ent.jsonld_fields["price"].normalized_value) if "price" in ent.jsonld_fields and ent.jsonld_fields["price"].normalized_value is not None else None
    curr_val = str(ent.jsonld_fields["currency"].normalized_value) if "currency" in ent.jsonld_fields else None

    raw_ld = report.fix.jsonld_before or {}
    schema_str = json.dumps(raw_ld, sort_keys=True, ensure_ascii=False)
    schema_sha = hashlib.sha256(schema_str.encode("utf-8")).hexdigest()
    ts = utc_now_iso()

    cur = con.execute(
        """INSERT INTO pdp_baselines(
               url, url_hash, captured_at, platform, has_jsonld, variant_count,
               has_gtin, has_shipping, has_return_policy, price, currency, schema_sha256, schema_json
           ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (norm, uhash, ts, ent.platform, has_ld, var_c, has_gtin, has_ship, has_ret, price_val, curr_val, schema_sha, schema_str),
    )
    con.commit()
    return {
        "baseline_id": cur.lastrowid,
        "url": norm,
        "url_hash": uhash,
        "captured_at": ts,
        "has_jsonld": bool(has_ld),
        "variant_count": var_c,
        "has_gtin": bool(has_gtin),
        "has_shipping": bool(has_ship),
        "has_return_policy": bool(has_ret),
        "price": price_val,
    }


def compare_to_baseline(con: sqlite3.Connection, html: str, url: str, *, baseline_id: int | None = None) -> dict[str, Any]:
    """Compare current PDP HTML against its stored baseline and return triggered drift findings."""
    ensure_drift_tables(con)
    norm = normalize_url(url) or url
    uhash = _url_hash(norm)

    if baseline_id is not None:
        row = con.execute("SELECT * FROM pdp_baselines WHERE id=? AND url_hash=?", (baseline_id, uhash)).fetchone()
    else:
        row = con.execute("SELECT * FROM pdp_baselines WHERE url_hash=? ORDER BY id DESC LIMIT 1", (uhash,)).fetchone()

    if not row:
        return {"status": "error", "message": f"No baseline found for {norm}"}

    report = analyze_pdp(html, url)
    ent = report.entity
    now_ld = bool(ent.jsonld_fields) or ent.jsonld_variant_count > 0
    now_var = ent.jsonld_variant_count
    now_gtin = "gtin" in ent.jsonld_fields
    now_ship = "shipping_details" in ent.jsonld_fields
    now_ret = "return_policy" in ent.jsonld_fields
    now_price = float(ent.jsonld_fields["price"].normalized_value) if "price" in ent.jsonld_fields and ent.jsonld_fields["price"].normalized_value is not None else None

    findings: list[ValidationFinding] = []
    if row["has_jsonld"] and not now_ld:
        findings.append(
            ValidationFinding(
                rule_id="SCHEMA_REMOVED",
                severity=Severity.ERROR,
                field_path="@type",
                message="Product/ProductGroup JSON-LD was present in baseline but has been completely removed.",
            )
        )
    if row["variant_count"] and now_var < row["variant_count"]:
        findings.append(
            ValidationFinding(
                rule_id="VARIANTS_DROPPED",
                severity=Severity.ERROR,
                field_path="hasVariant",
                message=f"JSON-LD variant count dropped from {row['variant_count']} to {now_var}.",
                evidence_value={"before": row["variant_count"], "after": now_var},
            )
        )
    if row["has_gtin"] and not now_gtin:
        findings.append(
            ValidationFinding(
                rule_id="GTIN_REMOVED",
                severity=Severity.ERROR,
                field_path="gtin",
                message="GTIN was present in baseline JSON-LD but is now missing.",
            )
        )
    if row["has_shipping"] and not now_ship:
        findings.append(
            ValidationFinding(
                rule_id="SHIPPING_SCHEMA_REMOVED",
                severity=Severity.WARNING,
                field_path="shippingDetails",
                message="OfferShippingDetails was present in baseline JSON-LD but is now missing.",
            )
        )
    if row["has_return_policy"] and not now_ret:
        findings.append(
            ValidationFinding(
                rule_id="RETURN_POLICY_SCHEMA_REMOVED",
                severity=Severity.WARNING,
                field_path="hasMerchantReturnPolicy",
                message="MerchantReturnPolicy was present in baseline JSON-LD but is now missing.",
            )
        )
    if row["price"] is not None and now_price is not None and round(row["price"], 2) != round(now_price, 2):
        findings.append(
            ValidationFinding(
                rule_id="PRICE_DRIFT",
                severity=Severity.INFORMATION,
                field_path="offers.price",
                message=f"Offer price changed from {row['price']} to {now_price}.",
                evidence_value={"before": row["price"], "after": now_price},
            )
        )

    return {
        "status": "ok",
        "url": norm,
        "baseline_id": row["id"],
        "drift_detected": any(f.severity in (Severity.ERROR, Severity.WARNING) for f in findings),
        "findings": [f.model_dump() for f in findings],
    }
