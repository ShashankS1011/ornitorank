"""Pure extraction helpers & Phase 1 Multi-Source Extraction Engine (no network).

Every returned value is observed, never guessed.
Preserves full backwards compatibility with legacy functions (`detect_platform`,
`extract_ld_nodes`, `product_nodes`, `ld_observed`, `visible_text`, `page_signals`,
`backend_js_signals`) while adding structured `extract_multi_source(...)` powered by
`extruct` (JSON-LD, Microdata, RDFa, OpenGraph) and `chompjs` (Embedded JS objects).
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any

import chompjs
import extruct
from bs4 import BeautifulSoup
from w3lib.html import get_base_url

from .models import (
    CrawlStatus,
    EvidenceField,
    ExtractedVariantRecord,
    MultiSourceExtractionBundle,
    SourceProductRecord,
    SourceType,
)
from .normalizers import (
    is_valid_absolute_image_url,
    normalize_availability,
    normalize_currency,
    normalize_url,
    parse_price,
    validate_gtin,
)

GTIN_KEYS = ("gtin", "gtin8", "gtin12", "gtin13", "gtin14", "isbn", "ean", "barcode")

SHIP_RE = re.compile(
    r"(free shipping|ships? (in|within)|delivery (in|within)|delivered (in|within)|"
    r"ücretsiz kargo|kargo (ücretsiz|bedava)|aynı gün kargo|"
    r"\d+\s*[-–]\s*\d+\s*(business\s*)?(days|iş günü|gün)(\s*içinde\s*kargo)?)",
    re.I,
)
RETURN_RE = re.compile(
    r"(\d+[- ]day returns?|returns? (accepted )?within \d+|free returns?|money[- ]back|"
    r"\d+\s*gün(de|\s*içinde)?\s*(ücretsiz\s*)?iade|ücretsiz iade|koşulsuz iade)",
    re.I,
)
PRICE_HTML_RE = re.compile(
    r"(?:(₺|TL|TRY|\$|USD|€|EUR|£|GBP)\s*(\d{1,3}(?:[.,]\d{3})*(?:[.,]\d{2})?|\d+(?:[.,]\d{2})?)"
    r"|(\d{1,3}(?:[.,]\d{3})*(?:[.,]\d{2})?|\d+(?:[.,]\d{2})?)\s*(₺|TL|TRY|\$|USD|€|EUR|£|GBP))",
    re.I,
)


# ==============================================================================
# LEGACY HELPERS (Preserved for 100% API compatibility with verify.py / runner.py)
# ==============================================================================
def detect_platform(html: str) -> str:
    low = html.lower()
    if "cdn.shopify.com" in low or "shopify.theme" in low or "shopifyanalytics" in low:
        return "Shopify"
    if "cdn.myikas.com" in low or "myikas.com" in low:
        return "ikas"
    if "ideasoft" in low or "myideasoft.com" in low:
        return "IdeaSoft"
    if "ticimax" in low or "productdetailmodel" in low:
        return "Ticimax"
    if "tsoft" in low or "t-soft" in low:
        return "T-Soft"
    if "akinon" in low or "omnipazar" in low:
        return "Akinon"
    if "woocommerce" in low or "wp-content" in low:
        return "WooCommerce"
    return "Custom/Other"


def extract_ld_nodes(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    nodes: list[dict] = []

    def add(d):
        if isinstance(d, list):
            for i in d:
                add(i)
        elif isinstance(d, dict):
            if isinstance(d.get("@graph"), list):
                add(d["@graph"])
            else:
                nodes.append(d)

    for sc in soup.find_all("script", type=lambda t: t and "ld+json" in t.lower()):
        raw = sc.get_text().strip()
        if not raw:
            continue
        try:
            add(json.loads(raw, strict=False))
        except Exception:
            continue
    return nodes


def _types(n: dict) -> list[str]:
    t = n.get("@type")
    out = []
    for x in (t if isinstance(t, list) else ([t] if t else [])):
        if x:
            s = str(x).rsplit("/", 1)[-1].rsplit("#", 1)[-1]
            out.append(s)
    return out


def product_nodes(nodes: list[dict]) -> list[dict]:
    return [n for n in nodes if any(t in ("Product", "ProductGroup", "IndividualProduct", "ProductModel") for t in _types(n))]


def _walk(o):
    if isinstance(o, dict):
        for k, v in o.items():
            yield k, v
            yield from _walk(v)
    elif isinstance(o, list):
        for i in o:
            yield from _walk(i)


def _has_key(o, names: tuple[str, ...]) -> bool:
    return any(k in names for k, _ in _walk(o))


def _nonempty_value(o, names: tuple[str, ...]) -> bool:
    for k, v in _walk(o):
        if k in names and isinstance(v, (str, int)) and str(v).strip():
            return True
    return False


def ld_observed(prods: list[dict]) -> dict:
    """What the structured data actually contains for this page."""
    if not prods:
        return {"has_product": False}
    p0 = prods[0]
    variants = 0
    for p in prods:
        if isinstance(p.get("hasVariant"), list):
            variants = max(variants, len(p["hasVariant"]))
        offers = p.get("offers")
        if isinstance(offers, list):
            variants = max(variants, len(offers))
        elif isinstance(offers, dict):
            if isinstance(offers.get("offers"), list):
                variants = max(variants, len(offers["offers"]))
            else:
                variants = max(variants, 1)
    img = p0.get("image")
    img0 = img[0] if isinstance(img, list) and img else (img.get("url") if isinstance(img, dict) else img)
    sku_blank = True
    for p in prods:
        if _nonempty_value(p, ("sku",)):
            sku_blank = False
    return {
        "has_product": True,
        "types": sorted({t for p in prods for t in _types(p)}),
        "variants": variants,
        "gtin": any(_nonempty_value(p, GTIN_KEYS) for p in prods),
        "mpn": any(_nonempty_value(p, ("mpn",)) for p in prods),
        "brand": any(bool(p.get("brand")) for p in prods),
        "sku_blank": sku_blank,
        "shipping": any(_has_key(p, ("shippingDetails",)) for p in prods),
        "return_policy": any(_has_key(p, ("hasMerchantReturnPolicy",)) for p in prods),
        "image_bad": bool(isinstance(img0, str) and img0 and not re.match(r"^(https?:)?//", img0.strip())),
        "node_excerpt": json.dumps(p0, ensure_ascii=False)[:600],
    }


def visible_text(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for t in soup(["script", "style", "noscript"]):
        t.decompose()
    return re.sub(r"\s+", " ", soup.get_text(" "))


def page_signals(html: str) -> dict:
    txt = visible_text(html)
    low = html.lower()
    js_shell = len(txt) < 800 and ('id="root"' in low or "__next_data__" in low or "__nuxt__" in low)
    m_ship = SHIP_RE.search(txt)
    m_ret = RETURN_RE.search(txt)
    schema_apps = [a for a in ("json-ld-for-seo", "smartseo", "schemaplus", "tinyseo", "avada-seo", "sherlock", "rich-snippets") if a in low]
    return {
        "text_len": len(txt),
        "js_shell": js_shell,
        "shipping_text": m_ship.group(0) if m_ship else "",
        "return_text": m_ret.group(0) if m_ret else "",
        "schema_apps": schema_apps,
        "microdata_product": bool(re.search(r'itemtype\s*=\s*["\']https?://schema\.org/Product', html, re.I)),
    }


def backend_js_signals(html: str) -> dict:
    variants, barcode, example = 0, False, ""
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if m:
        nd = m.group(1)
        variants = max(variants, len(re.findall(r'"variantValues"\s*:', nd)))
        bm = re.search(r'"barcodeList"\s*:\s*\[\s*"([^"]+)"', nd) or re.search(r'"barcode"\s*:\s*"(\d{8,14})"', nd)
        if bm:
            barcode, example = True, bm.group(1)
    if "productDetailModel" in html:
        variants = max(variants, len(set(re.findall(r'"VaryasyonID"\s*:\s*\d+', html))))
        bm = re.search(r'"Barkod"\s*:\s*"(\d{6,14})"', html)
        if bm:
            barcode, example = True, bm.group(1)
    if not barcode:
        bm = re.search(r'"(?:barcode|gtin|barkod)"\s*:\s*"(\d{8,14})"', html, re.I)
        if bm:
            barcode, example = True, bm.group(1)
    return {"variants": variants, "barcode": barcode, "barcode_example": example}


# ==============================================================================
# PHASE 1: MULTI-SOURCE EXTRACTION ENGINE (extruct + chompjs + HTML + Shopify API)
# ==============================================================================
def _mk_ev(
    field_name: str,
    raw_val: Any,
    norm_val: Any,
    source_type: SourceType,
    source_url: str,
    locator: str,
    method: str,
    confidence: float = 1.0,
    snippet: str = "",
) -> EvidenceField:
    snip = snippet or (json.dumps(raw_val, ensure_ascii=False) if isinstance(raw_val, (dict, list)) else str(raw_val))
    return EvidenceField(
        field_name=field_name,
        raw_value=raw_val,
        normalized_value=norm_val,
        source_type=source_type,
        source_url=source_url,
        source_locator=locator,
        extraction_method=method,
        confidence=confidence,
        raw_snippet=snip[:400],
    )


def _extract_brand_str(raw_brand: Any) -> str | None:
    if isinstance(raw_brand, str) and raw_brand.strip():
        return raw_brand.strip()
    if isinstance(raw_brand, dict):
        name = raw_brand.get("name") or raw_brand.get("properties", {}).get("name")
        if isinstance(name, list) and name:
            name = name[0]
        if isinstance(name, str) and name.strip():
            return name.strip()
    if isinstance(raw_brand, list) and raw_brand:
        return _extract_brand_str(raw_brand[0])
    return None


def _extract_first_gtin(obj: dict[str, Any]) -> tuple[str | None, str | None]:
    """Return (key_name, raw_gtin_string) if present in dict."""
    for k in GTIN_KEYS:
        val = obj.get(k)
        if isinstance(val, list) and val:
            val = val[0]
        if val is not None and str(val).strip():
            return k, str(val).strip()
    return None, None


def _parse_jsonld_product_node(node: dict[str, Any], page_url: str, block_idx: int) -> SourceProductRecord:
    locator = f"script[type='application/ld+json'][{block_idx}]"
    rec = SourceProductRecord(
        source_type=SourceType.JSON_LD,
        source_url=page_url,
        source_locator=locator,
        raw_payload=node,
    )

    raw_url = node.get("url") or node.get("@id")
    if isinstance(raw_url, str):
        rec.canonical_url = normalize_url(raw_url, page_url)

    rec.product_id = str(node.get("productID") or node.get("@id") or "").strip() or None
    rec.group_id = str(node.get("productGroupID") or "").strip() or None

    # Name
    if node.get("name") and str(node.get("name")).strip():
        raw_n = node["name"]
        rec.name = _mk_ev("name", raw_n, str(raw_n).strip(), SourceType.JSON_LD, page_url, f"{locator}.name", "extruct.json-ld")

    # Description
    if node.get("description") and str(node.get("description")).strip():
        raw_d = node["description"]
        clean_d = re.sub(r"<[^>]+>", " ", str(raw_d)).strip()
        rec.description = _mk_ev("description", raw_d, clean_d, SourceType.JSON_LD, page_url, f"{locator}.description", "extruct.json-ld")

    # Brand
    b_str = _extract_brand_str(node.get("brand"))
    if b_str:
        rec.brand = _mk_ev("brand", node.get("brand"), b_str, SourceType.JSON_LD, page_url, f"{locator}.brand", "extruct.json-ld")

    # SKU (Note: preserve raw whitespace-only SKU if present so validation/gap engine detects blank SKU!)
    if "sku" in node and node["sku"] is not None:
        raw_sku = str(node["sku"])
        norm_sku = raw_sku.strip() or None
        if norm_sku:
            rec.sku = _mk_ev("sku", raw_sku, norm_sku, SourceType.JSON_LD, page_url, f"{locator}.sku", "extruct.json-ld")

    # MPN
    if node.get("mpn") and str(node["mpn"]).strip():
        raw_mpn = str(node["mpn"]).strip()
        rec.mpn = _mk_ev("mpn", node["mpn"], raw_mpn, SourceType.JSON_LD, page_url, f"{locator}.mpn", "extruct.json-ld")

    # GTIN
    g_key, g_raw = _extract_first_gtin(node)
    if g_raw:
        g_info = validate_gtin(g_raw)
        rec.gtin = _mk_ev(
            "gtin",
            g_raw,
            g_info["digits"] if g_info["valid"] else g_raw,
            SourceType.JSON_LD,
            page_url,
            f"{locator}.{g_key}",
            "extruct.json-ld",
            confidence=1.0 if g_info["valid"] else 0.3,
        )

    # Image
    raw_img = node.get("image")
    img_str = None
    if isinstance(raw_img, str):
        img_str = raw_img
    elif isinstance(raw_img, list) and raw_img:
        first_img = raw_img[0]
        img_str = first_img.get("url") if isinstance(first_img, dict) else str(first_img)
    elif isinstance(raw_img, dict):
        img_str = raw_img.get("url") or raw_img.get("contentUrl")
    if img_str and str(img_str).strip():
        valid_abs = is_valid_absolute_image_url(img_str)
        norm_img = normalize_url(img_str, page_url) if valid_abs else img_str.strip()
        rec.image_url = _mk_ev(
            "image_url",
            img_str,
            norm_img,
            SourceType.JSON_LD,
            page_url,
            f"{locator}.image",
            "extruct.json-ld",
            confidence=1.0 if valid_abs else 0.4,
        )

    # Material
    if node.get("material") and str(node.get("material")).strip():
        rec.material = _mk_ev("material", node["material"], str(node["material"]).strip(), SourceType.JSON_LD, page_url, f"{locator}.material", "extruct.json-ld")

    # Offers & Variants (ProductGroup.hasVariant or Product.offers)
    offers_raw = node.get("offers")
    offers_list: list[dict] = []
    if isinstance(offers_raw, dict):
        if isinstance(offers_raw.get("offers"), list):
            offers_list = [o for o in offers_raw["offers"] if isinstance(o, dict)]
        else:
            offers_list = [offers_raw]
    elif isinstance(offers_raw, list):
        offers_list = [o for o in offers_raw if isinstance(o, dict)]

    if offers_list:
        o0 = offers_list[0]
        raw_p = o0.get("price") if o0.get("price") is not None else o0.get("lowPrice")
        p_val = parse_price(raw_p)
        if p_val is not None:
            rec.price = _mk_ev("price", raw_p, p_val, SourceType.JSON_LD, page_url, f"{locator}.offers[0].price", "extruct.json-ld")
        raw_curr = o0.get("priceCurrency")
        curr_val = normalize_currency(raw_curr)
        if curr_val:
            rec.currency = _mk_ev("currency", raw_curr, curr_val, SourceType.JSON_LD, page_url, f"{locator}.offers[0].priceCurrency", "extruct.json-ld")
        raw_avail = o0.get("availability")
        avail_val = normalize_availability(raw_avail)
        if avail_val:
            rec.availability = _mk_ev("availability", raw_avail, avail_val, SourceType.JSON_LD, page_url, f"{locator}.offers[0].availability", "extruct.json-ld")

        ship = node.get("shippingDetails") or o0.get("shippingDetails")
        if ship:
            rec.shipping_details = _mk_ev("shipping_details", ship, ship, SourceType.JSON_LD, page_url, f"{locator}.shippingDetails", "extruct.json-ld")
        ret = node.get("hasMerchantReturnPolicy") or o0.get("hasMerchantReturnPolicy")
        if ret:
            rec.return_policy = _mk_ev("return_policy", ret, ret, SourceType.JSON_LD, page_url, f"{locator}.hasMerchantReturnPolicy", "extruct.json-ld")

    # Variants from hasVariant
    has_variant = node.get("hasVariant")
    if isinstance(has_variant, list) and has_variant:
        for v_idx, v in enumerate(has_variant):
            if not isinstance(v, dict):
                continue
            v_loc = f"{locator}.hasVariant[{v_idx}]"
            v_off = v.get("offers")
            if isinstance(v_off, list) and v_off:
                v_off = v_off[0]
            if not isinstance(v_off, dict):
                v_off = {}
            v_sku = str(v.get("sku") or v_off.get("sku") or "").strip() or None
            _, v_gtin_raw = _extract_first_gtin(v)
            if not v_gtin_raw:
                _, v_gtin_raw = _extract_first_gtin(v_off)
            v_price = parse_price(v_off.get("price"))
            v_curr = normalize_currency(v_off.get("priceCurrency")) or (rec.currency.normalized_value if rec.currency else None)
            v_avail = normalize_availability(v_off.get("availability"))
            v_url = normalize_url(v_off.get("url") or v.get("url"), page_url)
            v_ev: dict[str, EvidenceField] = {}
            if v_price is not None:
                v_ev["price"] = _mk_ev("price", v_off.get("price"), v_price, SourceType.JSON_LD, page_url, f"{v_loc}.offers.price", "extruct.json-ld")
            if v_sku:
                v_ev["sku"] = _mk_ev("sku", v_sku, v_sku, SourceType.JSON_LD, page_url, f"{v_loc}.sku", "extruct.json-ld")
            if v_gtin_raw:
                gi = validate_gtin(v_gtin_raw)
                v_ev["gtin"] = _mk_ev("gtin", v_gtin_raw, gi["digits"] if gi["valid"] else v_gtin_raw, SourceType.JSON_LD, page_url, f"{v_loc}.gtin", "extruct.json-ld", confidence=1.0 if gi["valid"] else 0.3)
            rec.variants.append(
                ExtractedVariantRecord(
                    source_type=SourceType.JSON_LD,
                    source_url=page_url,
                    source_locator=v_loc,
                    variant_id=str(v.get("@id") or v.get("productID") or "").strip() or None,
                    sku=v_sku,
                    gtin=v_gtin_raw,
                    title=str(v.get("name") or "").strip() or None,
                    price=v_price,
                    currency=v_curr,
                    availability=v_avail,
                    url=v_url,
                    evidence=v_ev,
                )
            )
            if not rec.price and v_price is not None:
                rec.price = v_ev["price"]
            if not rec.currency and v_curr:
                rec.currency = _mk_ev("currency", v_off.get("priceCurrency"), v_curr, SourceType.JSON_LD, page_url, f"{v_loc}.offers.priceCurrency", "extruct.json-ld")
            if not rec.availability and v_avail:
                rec.availability = _mk_ev("availability", v_off.get("availability"), v_avail, SourceType.JSON_LD, page_url, f"{v_loc}.offers.availability", "extruct.json-ld")
            if not rec.gtin and v_gtin_raw and "gtin" in v_ev:
                rec.gtin = v_ev["gtin"]
            if not rec.sku and v_sku and "sku" in v_ev:
                rec.sku = v_ev["sku"]
    elif offers_list:
        for o_idx, o in enumerate(offers_list):
            o_loc = f"{locator}.offers[{o_idx}]"
            o_sku = str(o.get("sku") or (node.get("sku") if len(offers_list) == 1 else "") or "").strip() or None
            _, o_gtin = _extract_first_gtin(o)
            if not o_gtin and len(offers_list) == 1:
                _, o_gtin = _extract_first_gtin(node)
            o_price = parse_price(o.get("price") if o.get("price") is not None else o.get("lowPrice"))
            o_curr = normalize_currency(o.get("priceCurrency"))
            o_avail = normalize_availability(o.get("availability"))
            o_url = normalize_url(o.get("url") or node.get("url"), page_url)
            o_ev: dict[str, EvidenceField] = {}
            if o_price is not None:
                o_ev["price"] = _mk_ev("price", o.get("price"), o_price, SourceType.JSON_LD, page_url, f"{o_loc}.price", "extruct.json-ld")
            rec.variants.append(
                ExtractedVariantRecord(
                    source_type=SourceType.JSON_LD,
                    source_url=page_url,
                    source_locator=o_loc,
                    sku=o_sku,
                    gtin=o_gtin,
                    title=str(o.get("name") or node.get("name") or "").strip() or None,
                    price=o_price,
                    currency=o_curr,
                    availability=o_avail,
                    url=o_url,
                    evidence=o_ev,
                )
            )

    return rec


def _parse_microdata_item(item: dict[str, Any], page_url: str, idx: int) -> SourceProductRecord | None:
    item_type = str(item.get("type") or "")
    if "Product" not in item_type:
        return None
    props = item.get("properties") or {}
    if not isinstance(props, dict):
        return None

    locator = f"microdata.Product[{idx}]"
    rec = SourceProductRecord(
        source_type=SourceType.MICRODATA,
        source_url=page_url,
        source_locator=locator,
        raw_payload=item,
    )

    def _first_prop(k: str) -> Any:
        v = props.get(k)
        return v[0] if isinstance(v, list) and v else v

    name_v = _first_prop("name")
    if isinstance(name_v, str) and name_v.strip():
        rec.name = _mk_ev("name", name_v, name_v.strip(), SourceType.MICRODATA, page_url, f"{locator}.itemprop[name]", "extruct.microdata")

    desc_v = _first_prop("description")
    if isinstance(desc_v, str) and desc_v.strip():
        rec.description = _mk_ev("description", desc_v, desc_v.strip(), SourceType.MICRODATA, page_url, f"{locator}.itemprop[description]", "extruct.microdata")

    brand_v = _extract_brand_str(_first_prop("brand"))
    if brand_v:
        rec.brand = _mk_ev("brand", _first_prop("brand"), brand_v, SourceType.MICRODATA, page_url, f"{locator}.itemprop[brand]", "extruct.microdata")

    sku_v = _first_prop("sku")
    if sku_v and str(sku_v).strip():
        rec.sku = _mk_ev("sku", sku_v, str(sku_v).strip(), SourceType.MICRODATA, page_url, f"{locator}.itemprop[sku]", "extruct.microdata")

    for gk in GTIN_KEYS:
        gv = _first_prop(gk)
        if gv and str(gv).strip():
            gi = validate_gtin(gv)
            rec.gtin = _mk_ev(
                "gtin",
                gv,
                gi["digits"] if gi["valid"] else str(gv).strip(),
                SourceType.MICRODATA,
                page_url,
                f"{locator}.itemprop[{gk}]",
                "extruct.microdata",
                confidence=0.95 if gi["valid"] else 0.3,
            )
            break

    img_v = _first_prop("image")
    if isinstance(img_v, str) and img_v.strip():
        rec.image_url = _mk_ev("image_url", img_v, normalize_url(img_v, page_url) or img_v.strip(), SourceType.MICRODATA, page_url, f"{locator}.itemprop[image]", "extruct.microdata")

    # Offers inside Microdata or direct price property
    offers_v = props.get("offers")
    offer_items = offers_v if isinstance(offers_v, list) else ([offers_v] if offers_v else [])
    price_raw = _first_prop("price")
    curr_raw = _first_prop("priceCurrency")
    avail_raw = _first_prop("availability")

    for o_item in offer_items:
        if isinstance(o_item, dict):
            o_props = o_item.get("properties") or o_item
            if price_raw is None:
                price_raw = o_props.get("price")
                if isinstance(price_raw, list) and price_raw:
                    price_raw = price_raw[0]
            if curr_raw is None:
                curr_raw = o_props.get("priceCurrency")
                if isinstance(curr_raw, list) and curr_raw:
                    curr_raw = curr_raw[0]
            if avail_raw is None:
                avail_raw = o_props.get("availability")
                if isinstance(avail_raw, list) and avail_raw:
                    avail_raw = avail_raw[0]

    p_val = parse_price(price_raw)
    if p_val is not None:
        rec.price = _mk_ev("price", price_raw, p_val, SourceType.MICRODATA, page_url, f"{locator}.itemprop[price]", "extruct.microdata")
    c_val = normalize_currency(curr_raw) or (normalize_currency(price_raw) if isinstance(price_raw, str) else None)
    if c_val:
        rec.currency = _mk_ev("currency", curr_raw or price_raw, c_val, SourceType.MICRODATA, page_url, f"{locator}.itemprop[priceCurrency]", "extruct.microdata")
    a_val = normalize_availability(avail_raw)
    if a_val:
        rec.availability = _mk_ev("availability", avail_raw, a_val, SourceType.MICRODATA, page_url, f"{locator}.itemprop[availability]", "extruct.microdata")

    if rec.price or rec.sku or rec.name:
        rec.variants.append(
            ExtractedVariantRecord(
                source_type=SourceType.MICRODATA,
                source_url=page_url,
                source_locator=locator,
                sku=rec.sku.normalized_value if rec.sku else None,
                gtin=rec.gtin.normalized_value if rec.gtin else None,
                title=rec.name.normalized_value if rec.name else None,
                price=rec.price.normalized_value if rec.price else None,
                currency=rec.currency.normalized_value if rec.currency else None,
                availability=rec.availability.normalized_value if rec.availability else None,
            )
        )
    return rec


def _parse_opengraph(og_list: list[dict], html: str, page_url: str) -> SourceProductRecord | None:
    props: dict[str, str] = {}
    for item in og_list or []:
        for k, v in (item.get("properties") or []):
            if k and v and k not in props:
                props[k.lower()] = str(v).strip()

    # Fallback direct meta tag check for product:price:amount / og:price:amount
    soup = BeautifulSoup(html, "html.parser")
    for m in soup.find_all("meta", property=True):
        prop_name = str(m.get("property") or "").lower().strip()
        content = str(m.get("content") or "").strip()
        if prop_name and content and prop_name not in props:
            props[prop_name] = content

    if not any(k in props for k in ("og:title", "og:image", "og:description", "product:price:amount", "og:price:amount", "product:brand")):
        return None

    rec = SourceProductRecord(
        source_type=SourceType.OPENGRAPH,
        source_url=page_url,
        source_locator="head > meta[property^='og:'/'product:']",
        raw_payload=props,
    )
    if props.get("og:title"):
        rec.name = _mk_ev("name", props["og:title"], props["og:title"], SourceType.OPENGRAPH, page_url, "meta[property='og:title']", "extruct.opengraph", confidence=0.85)
    if props.get("og:description"):
        rec.description = _mk_ev("description", props["og:description"], props["og:description"], SourceType.OPENGRAPH, page_url, "meta[property='og:description']", "extruct.opengraph", confidence=0.85)
    if props.get("og:image"):
        rec.image_url = _mk_ev("image_url", props["og:image"], normalize_url(props["og:image"], page_url) or props["og:image"], SourceType.OPENGRAPH, page_url, "meta[property='og:image']", "extruct.opengraph", confidence=0.9)
    if props.get("product:brand") or props.get("og:brand"):
        b = props.get("product:brand") or props.get("og:brand")
        rec.brand = _mk_ev("brand", b, b, SourceType.OPENGRAPH, page_url, "meta[property='product:brand']", "extruct.opengraph", confidence=0.9)

    raw_p = props.get("product:price:amount") or props.get("og:price:amount")
    if raw_p:
        pv = parse_price(raw_p)
        if pv is not None:
            rec.price = _mk_ev("price", raw_p, pv, SourceType.OPENGRAPH, page_url, "meta[property='product:price:amount']", "extruct.opengraph", confidence=0.9)
    raw_c = props.get("product:price:currency") or props.get("og:price:currency")
    if raw_c:
        cv = normalize_currency(raw_c)
        if cv:
            rec.currency = _mk_ev("currency", raw_c, cv, SourceType.OPENGRAPH, page_url, "meta[property='product:price:currency']", "extruct.opengraph", confidence=0.9)
    raw_a = props.get("product:availability") or props.get("og:availability")
    if raw_a:
        av = normalize_availability(raw_a)
        if av:
            rec.availability = _mk_ev("availability", raw_a, av, SourceType.OPENGRAPH, page_url, "meta[property='product:availability']", "extruct.opengraph", confidence=0.9)
    return rec


def _extract_embedded_js_records(html: str, page_url: str) -> list[SourceProductRecord]:
    """Use `chompjs` and structured AST traversal to extract embedded JS product states:
    1. Next.js `script#__NEXT_DATA__` (ikas & headless storefronts)
    2. Ticimax `productDetailModel`
    3. Shopify `ShopifyAnalytics.meta` / `meta = {"product": ...}`
    """
    records: list[SourceProductRecord] = []
    soup = BeautifulSoup(html, "html.parser")

    # 1. __NEXT_DATA__ (ikas / Next.js)
    next_tag = soup.find("script", id="__NEXT_DATA__")
    if next_tag and next_tag.get_text():
        raw_next = next_tag.get_text().strip()
        try:
            nd = json.loads(raw_next)
        except Exception:
            try:
                nd = chompjs.parse_js_object(raw_next)
            except Exception:
                nd = None
        if isinstance(nd, dict):
            # Locate product object inside pageProps or recursive search
            prod_obj = None
            for k, v in _walk(nd):
                if k in ("product", "initialProduct", "productData") and isinstance(v, dict) and ("variants" in v or "name" in v or "title" in v):
                    prod_obj = v
                    break
            if prod_obj:
                loc = "script#__NEXT_DATA__.product"
                rec = SourceProductRecord(
                    source_type=SourceType.EMBEDDED_JS,
                    source_url=page_url,
                    source_locator=loc,
                    product_id=str(prod_obj.get("id") or "").strip() or None,
                    raw_payload=prod_obj,
                )
                title = prod_obj.get("name") or prod_obj.get("title")
                if title and str(title).strip():
                    rec.name = _mk_ev("name", title, str(title).strip(), SourceType.EMBEDDED_JS, page_url, f"{loc}.name", "chompjs.__NEXT_DATA__", confidence=0.95)
                b_str = _extract_brand_str(prod_obj.get("brand") or prod_obj.get("vendor"))
                if b_str:
                    rec.brand = _mk_ev("brand", prod_obj.get("brand") or prod_obj.get("vendor"), b_str, SourceType.EMBEDDED_JS, page_url, f"{loc}.brand", "chompjs.__NEXT_DATA__", confidence=0.95)

                vs = prod_obj.get("variants") or []
                if isinstance(vs, list):
                    for idx, v in enumerate(vs):
                        if not isinstance(v, dict):
                            continue
                        v_loc = f"{loc}.variants[{idx}]"
                        v_sku = str(v.get("sku") or "").strip() or None
                        b_list = v.get("barcodeList")
                        v_gtin = (str(b_list[0]).strip() if isinstance(b_list, list) and b_list else None) or str(v.get("barcode") or v.get("gtin") or "").strip() or None
                        # ikas price structure: prices[0].sellPrice or sellPrice or price
                        raw_p = v.get("sellPrice") or v.get("price")
                        raw_c = v.get("currency") or v.get("currencyCode")
                        if raw_p is None and isinstance(v.get("prices"), list) and v["prices"]:
                            p0 = v["prices"][0]
                            if isinstance(p0, dict):
                                raw_p = p0.get("discountPrice") or p0.get("sellPrice") or p0.get("buyPrice")
                                raw_c = raw_c or p0.get("currency") or p0.get("currencyCode") or p0.get("currencySymbol")
                        pv = parse_price(raw_p)
                        cv = normalize_currency(raw_c) or "TRY"
                        avail = normalize_availability(v.get("available") if "available" in v else (v.get("stock", 1) > 0 if isinstance(v.get("stock"), (int, float)) else None))
                        v_ev: dict[str, EvidenceField] = {}
                        if pv is not None:
                            v_ev["price"] = _mk_ev("price", raw_p, pv, SourceType.EMBEDDED_JS, page_url, f"{v_loc}.price", "chompjs.__NEXT_DATA__", confidence=0.95)
                        if v_sku:
                            v_ev["sku"] = _mk_ev("sku", v_sku, v_sku, SourceType.EMBEDDED_JS, page_url, f"{v_loc}.sku", "chompjs.__NEXT_DATA__", confidence=0.95)
                        if v_gtin:
                            gi = validate_gtin(v_gtin)
                            v_ev["gtin"] = _mk_ev("gtin", v_gtin, gi["digits"] if gi["valid"] else v_gtin, SourceType.EMBEDDED_JS, page_url, f"{v_loc}.barcode", "chompjs.__NEXT_DATA__", confidence=0.95 if gi["valid"] else 0.3)

                        rec.variants.append(
                            ExtractedVariantRecord(
                                source_type=SourceType.EMBEDDED_JS,
                                source_url=page_url,
                                source_locator=v_loc,
                                variant_id=str(v.get("id") or "").strip() or None,
                                sku=v_sku,
                                gtin=v_gtin,
                                title=str(v.get("name") or v.get("title") or "").strip() or None,
                                price=pv,
                                currency=cv,
                                availability=avail,
                                evidence=v_ev,
                            )
                        )
                        if not rec.price and pv is not None:
                            rec.price = v_ev["price"]
                        if not rec.currency and cv:
                            rec.currency = _mk_ev("currency", raw_c or cv, cv, SourceType.EMBEDDED_JS, page_url, f"{v_loc}.currency", "chompjs.__NEXT_DATA__", confidence=0.95)
                        if not rec.gtin and v_gtin and "gtin" in v_ev:
                            rec.gtin = v_ev["gtin"]
                        if not rec.sku and v_sku and "sku" in v_ev:
                            rec.sku = v_ev["sku"]
                        if not rec.availability and avail:
                            rec.availability = _mk_ev("availability", v.get("available"), avail, SourceType.EMBEDDED_JS, page_url, f"{v_loc}.available", "chompjs.__NEXT_DATA__", confidence=0.95)
                records.append(rec)

    # 2. Ticimax `productDetailModel` or Shopify `ShopifyAnalytics.meta`
    for sc in soup.find_all("script"):
        txt = sc.get_text() or ""
        if "productDetailModel" in txt:
            m = re.search(r"productDetailModel\s*=\s*(\{.*)", txt, re.S)
            if m:
                try:
                    pdm = chompjs.parse_js_object(m.group(1))
                except Exception:
                    pdm = None
                if isinstance(pdm, dict):
                    loc = "script:productDetailModel"
                    rec = SourceProductRecord(
                        source_type=SourceType.EMBEDDED_JS,
                        source_url=page_url,
                        source_locator=loc,
                        product_id=str(pdm.get("UrunID") or pdm.get("id") or "").strip() or None,
                        raw_payload=pdm,
                    )
                    u_adi = pdm.get("UrunAdi") or pdm.get("productName")
                    if u_adi:
                        rec.name = _mk_ev("name", u_adi, str(u_adi).strip(), SourceType.EMBEDDED_JS, page_url, f"{loc}.UrunAdi", "chompjs.productDetailModel", confidence=0.95)
                    marka = pdm.get("MarkaAdi") or pdm.get("brand")
                    if marka:
                        rec.brand = _mk_ev("brand", marka, str(marka).strip(), SourceType.EMBEDDED_JS, page_url, f"{loc}.MarkaAdi", "chompjs.productDetailModel", confidence=0.95)

                    v_list = pdm.get("Varyasyonlar") or pdm.get("products") or pdm.get("variants") or []
                    if isinstance(v_list, list) and v_list:
                        for v_idx, v in enumerate(v_list):
                            if not isinstance(v, dict):
                                continue
                            v_loc = f"{loc}.Varyasyonlar[{v_idx}]"
                            v_id = str(v.get("VaryasyonID") or v.get("id") or "").strip() or None
                            v_sku = str(v.get("StokKodu") or v.get("sku") or "").strip() or None
                            v_gtin = str(v.get("Barkod") or v.get("barcode") or v.get("gtin") or "").strip() or None
                            raw_p = v.get("IndirimliFiyati") or v.get("SatisFiyati") or v.get("price")
                            pv = parse_price(raw_p)
                            cv = normalize_currency(v.get("ParaBirimi") or pdm.get("ParaBirimi") or "TRY")
                            stok = v.get("StokAdedi", 1)
                            avail = "https://schema.org/InStock" if (isinstance(stok, (int, float)) and stok > 0) else "https://schema.org/OutOfStock"
                            v_ev: dict[str, EvidenceField] = {}
                            if pv is not None:
                                v_ev["price"] = _mk_ev("price", raw_p, pv, SourceType.EMBEDDED_JS, page_url, f"{v_loc}.SatisFiyati", "chompjs.productDetailModel", confidence=0.95)
                            if v_sku:
                                v_ev["sku"] = _mk_ev("sku", v_sku, v_sku, SourceType.EMBEDDED_JS, page_url, f"{v_loc}.StokKodu", "chompjs.productDetailModel", confidence=0.95)
                            if v_gtin:
                                gi = validate_gtin(v_gtin)
                                v_ev["gtin"] = _mk_ev("gtin", v_gtin, gi["digits"] if gi["valid"] else v_gtin, SourceType.EMBEDDED_JS, page_url, f"{v_loc}.Barkod", "chompjs.productDetailModel", confidence=0.95 if gi["valid"] else 0.3)

                            rec.variants.append(
                                ExtractedVariantRecord(
                                    source_type=SourceType.EMBEDDED_JS,
                                    source_url=page_url,
                                    source_locator=v_loc,
                                    variant_id=v_id,
                                    sku=v_sku,
                                    gtin=v_gtin,
                                    title=str(v.get("VaryasyonAdi") or u_adi or "").strip() or None,
                                    price=pv,
                                    currency=cv,
                                    availability=avail,
                                    evidence=v_ev,
                                )
                            )
                            if not rec.price and pv is not None:
                                rec.price = v_ev["price"]
                            if not rec.currency and cv:
                                rec.currency = _mk_ev("currency", v.get("ParaBirimi") or "TRY", cv, SourceType.EMBEDDED_JS, page_url, f"{v_loc}.ParaBirimi", "chompjs.productDetailModel", confidence=0.95)
                            if not rec.gtin and v_gtin and "gtin" in v_ev:
                                rec.gtin = v_ev["gtin"]
                            if not rec.sku and v_sku and "sku" in v_ev:
                                rec.sku = v_ev["sku"]
                            if not rec.availability:
                                rec.availability = _mk_ev("availability", stok, avail, SourceType.EMBEDDED_JS, page_url, f"{v_loc}.StokAdedi", "chompjs.productDetailModel", confidence=0.95)
                    records.append(rec)

        if "ShopifyAnalytics" in txt or "var meta =" in txt:
            m = re.search(r"(?:var\s+meta\s*=|ShopifyAnalytics\.meta\s*=)\s*(\{.*)", txt, re.S)
            if m:
                try:
                    s_meta = chompjs.parse_js_object(m.group(1))
                except Exception:
                    s_meta = None
                if isinstance(s_meta, dict) and isinstance(s_meta.get("product"), dict):
                    sp = s_meta["product"]
                    loc = "script:ShopifyAnalytics.meta.product"
                    rec = SourceProductRecord(
                        source_type=SourceType.EMBEDDED_JS,
                        source_url=page_url,
                        source_locator=loc,
                        product_id=str(sp.get("id") or "").strip() or None,
                        raw_payload=sp,
                    )
                    if sp.get("vendor"):
                        rec.brand = _mk_ev("brand", sp["vendor"], str(sp["vendor"]).strip(), SourceType.EMBEDDED_JS, page_url, f"{loc}.vendor", "chompjs.ShopifyAnalytics", confidence=0.95)
                    vs = sp.get("variants") or []
                    if isinstance(vs, list):
                        for v_idx, v in enumerate(vs):
                            if not isinstance(v, dict):
                                continue
                            v_loc = f"{loc}.variants[{v_idx}]"
                            # ShopifyAnalytics prices are in cents
                            pv = parse_price(v.get("price"), is_cents=True)
                            v_sku = str(v.get("sku") or "").strip() or None
                            v_ev: dict[str, EvidenceField] = {}
                            if pv is not None:
                                v_ev["price"] = _mk_ev("price", v.get("price"), pv, SourceType.EMBEDDED_JS, page_url, f"{v_loc}.price", "chompjs.ShopifyAnalytics", confidence=0.95)
                            if v_sku:
                                v_ev["sku"] = _mk_ev("sku", v_sku, v_sku, SourceType.EMBEDDED_JS, page_url, f"{v_loc}.sku", "chompjs.ShopifyAnalytics", confidence=0.95)
                            rec.variants.append(
                                ExtractedVariantRecord(
                                    source_type=SourceType.EMBEDDED_JS,
                                    source_url=page_url,
                                    source_locator=v_loc,
                                    variant_id=str(v.get("id") or "").strip() or None,
                                    sku=v_sku,
                                    title=str(v.get("name") or v.get("public_title") or "").strip() or None,
                                    price=pv,
                                    evidence=v_ev,
                                )
                            )
                            if not rec.price and pv is not None:
                                rec.price = v_ev["price"]
                            if not rec.sku and v_sku:
                                rec.sku = v_ev["sku"]
                    records.append(rec)

    return records


def _parse_shopify_product_json(shopify_product: dict[str, Any], page_url: str) -> SourceProductRecord:
    """Convert Shopify `/products/{handle}.js` or `/products.json` product node into a SourceProductRecord."""
    loc = "shopify_api:/products.json"
    handle = str(shopify_product.get("handle") or "").strip()
    rec = SourceProductRecord(
        source_type=SourceType.SHOPIFY_API,
        source_url=page_url,
        source_locator=loc,
        product_id=str(shopify_product.get("id") or "").strip() or None,
        group_id=handle or None,
        canonical_url=normalize_url(f"/products/{handle}", page_url) if handle else normalize_url(page_url),
        raw_payload=shopify_product,
    )
    if shopify_product.get("title"):
        t = str(shopify_product["title"]).strip()
        rec.name = _mk_ev("name", shopify_product["title"], t, SourceType.SHOPIFY_API, page_url, f"{loc}.title", "shopify.products_json", confidence=1.0)
    desc = shopify_product.get("body_html") or shopify_product.get("description")
    if desc and str(desc).strip():
        clean_d = re.sub(r"<[^>]+>", " ", str(desc)).strip()
        if clean_d:
            rec.description = _mk_ev("description", desc, clean_d, SourceType.SHOPIFY_API, page_url, f"{loc}.body_html", "shopify.products_json", confidence=1.0)
    if shopify_product.get("vendor"):
        v = str(shopify_product["vendor"]).strip()
        rec.brand = _mk_ev("brand", shopify_product["vendor"], v, SourceType.SHOPIFY_API, page_url, f"{loc}.vendor", "shopify.products_json", confidence=1.0)

    img = shopify_product.get("featured_image")
    if not img and isinstance(shopify_product.get("images"), list) and shopify_product["images"]:
        first_i = shopify_product["images"][0]
        img = first_i.get("src") if isinstance(first_i, dict) else str(first_i)
    if isinstance(img, dict):
        img = img.get("src") or img.get("url")
    if img and str(img).strip():
        norm_img = normalize_url(str(img), page_url)
        rec.image_url = _mk_ev("image_url", img, norm_img or str(img).strip(), SourceType.SHOPIFY_API, page_url, f"{loc}.images[0]", "shopify.products_json", confidence=1.0)

    variants = shopify_product.get("variants") or []
    for idx, v in enumerate(variants):
        if not isinstance(v, dict):
            continue
        v_loc = f"{loc}.variants[{idx}]"
        v_id = str(v.get("id") or "").strip() or None
        v_sku = str(v.get("sku") or "").strip() or None
        v_gtin = str(v.get("barcode") or "").strip() or None
        raw_p = v.get("price")
        # In /products/{handle}.js price is integer cents (e.g. 85000); in /products.json price is string decimal (e.g. "850.00")
        is_cents = isinstance(raw_p, int) and not isinstance(raw_p, bool)
        pv = parse_price(raw_p, is_cents=is_cents)
        avail = normalize_availability(v.get("available", True))
        v_url = normalize_url(f"{page_url}?variant={v_id}", page_url) if v_id else normalize_url(page_url)

        opts: dict[str, str] = {}
        for opt_k in ("option1", "option2", "option3"):
            if v.get(opt_k):
                opts[opt_k] = str(v[opt_k]).strip()

        v_ev: dict[str, EvidenceField] = {}
        if pv is not None:
            v_ev["price"] = _mk_ev("price", raw_p, pv, SourceType.SHOPIFY_API, page_url, f"{v_loc}.price", "shopify.products_json", confidence=1.0)
        if v_sku:
            v_ev["sku"] = _mk_ev("sku", v_sku, v_sku, SourceType.SHOPIFY_API, page_url, f"{v_loc}.sku", "shopify.products_json", confidence=1.0)
        if v_gtin:
            gi = validate_gtin(v_gtin)
            v_ev["gtin"] = _mk_ev(
                "gtin",
                v_gtin,
                gi["digits"] if gi["valid"] else v_gtin,
                SourceType.SHOPIFY_API,
                page_url,
                f"{v_loc}.barcode",
                "shopify.products_json",
                confidence=1.0 if gi["valid"] else 0.3,
            )

        rec.variants.append(
            ExtractedVariantRecord(
                source_type=SourceType.SHOPIFY_API,
                source_url=page_url,
                source_locator=v_loc,
                variant_id=v_id,
                sku=v_sku,
                gtin=v_gtin,
                title=str(v.get("title") or v.get("name") or "").strip() or None,
                price=pv,
                availability=avail,
                url=v_url,
                options=opts,
                evidence=v_ev,
            )
        )
        if not rec.price and pv is not None:
            rec.price = v_ev["price"]
        if not rec.sku and v_sku and "sku" in v_ev:
            rec.sku = v_ev["sku"]
        if not rec.gtin and v_gtin and "gtin" in v_ev:
            rec.gtin = v_ev["gtin"]
        if not rec.availability and avail:
            rec.availability = _mk_ev("availability", v.get("available", True), avail, SourceType.SHOPIFY_API, page_url, f"{v_loc}.available", "shopify.products_json", confidence=1.0)

    return rec


def _parse_woocommerce_product_json(wc_product: dict[str, Any], page_url: str) -> SourceProductRecord:
    """Convert WooCommerce Store API (`/wp-json/wc/store/v1/products`) product object into a SourceProductRecord."""
    loc = "woocommerce_api:/wp-json/wc/store/v1/products"
    permalink = str(wc_product.get("permalink") or page_url).strip()
    slug = str(wc_product.get("slug") or "").strip()
    rec = SourceProductRecord(
        source_type=SourceType.WOOCOMMERCE_API,
        source_url=page_url,
        source_locator=loc,
        product_id=str(wc_product.get("id") or "").strip() or None,
        group_id=slug or None,
        canonical_url=normalize_url(permalink, page_url),
        raw_payload=wc_product,
    )
    if wc_product.get("name"):
        t = str(wc_product["name"]).strip()
        rec.name = _mk_ev("name", wc_product["name"], t, SourceType.WOOCOMMERCE_API, page_url, f"{loc}.name", "woocommerce.store_api", confidence=1.0)

    desc = wc_product.get("description") or wc_product.get("short_description")
    if desc and str(desc).strip():
        clean_d = re.sub(r"<[^>]+>", " ", str(desc)).strip()
        if clean_d:
            rec.description = _mk_ev("description", desc, clean_d, SourceType.WOOCOMMERCE_API, page_url, f"{loc}.description", "woocommerce.store_api", confidence=1.0)

    # Brands array or brand attribute
    brands = wc_product.get("brands")
    if isinstance(brands, list) and brands:
        b0 = brands[0]
        b_name = b0.get("name") if isinstance(b0, dict) else str(b0)
        if b_name and str(b_name).strip():
            rec.brand = _mk_ev("brand", b0, str(b_name).strip(), SourceType.WOOCOMMERCE_API, page_url, f"{loc}.brands[0].name", "woocommerce.store_api", confidence=1.0)
    elif wc_product.get("brand"):
        b_str = _extract_brand_str(wc_product["brand"])
        if b_str:
            rec.brand = _mk_ev("brand", wc_product["brand"], b_str, SourceType.WOOCOMMERCE_API, page_url, f"{loc}.brand", "woocommerce.store_api", confidence=1.0)

    if wc_product.get("sku") and str(wc_product["sku"]).strip():
        s_val = str(wc_product["sku"]).strip()
        rec.sku = _mk_ev("sku", wc_product["sku"], s_val, SourceType.WOOCOMMERCE_API, page_url, f"{loc}.sku", "woocommerce.store_api", confidence=1.0)

    # WooCommerce 9.2+ native GTIN field is `global_unique_id` (or `gtin` / `barcode` / `ean`)
    raw_gtin = (
        wc_product.get("global_unique_id")
        or wc_product.get("gtin")
        or wc_product.get("ean")
        or wc_product.get("barcode")
    )
    if raw_gtin and str(raw_gtin).strip():
        g_str = str(raw_gtin).strip()
        gi = validate_gtin(g_str)
        rec.gtin = _mk_ev(
            "gtin",
            raw_gtin,
            gi["digits"] if gi["valid"] else g_str,
            SourceType.WOOCOMMERCE_API,
            page_url,
            f"{loc}.global_unique_id",
            "woocommerce.store_api",
            confidence=1.0 if gi["valid"] else 0.3,
        )

    images = wc_product.get("images")
    if isinstance(images, list) and images:
        first_i = images[0]
        img_src = first_i.get("src") if isinstance(first_i, dict) else str(first_i)
        if img_src and str(img_src).strip():
            norm_img = normalize_url(str(img_src), page_url)
            rec.image_url = _mk_ev("image_url", img_src, norm_img or str(img_src).strip(), SourceType.WOOCOMMERCE_API, page_url, f"{loc}.images[0].src", "woocommerce.store_api", confidence=1.0)

    prices = wc_product.get("prices") if isinstance(wc_product.get("prices"), dict) else {}
    minor_unit = int(prices.get("currency_minor_unit", 2)) if str(prices.get("currency_minor_unit", "2")).isdigit() else 2
    raw_p = prices.get("price") or prices.get("sale_price") or prices.get("regular_price") or wc_product.get("price")
    pv: float | None = None
    if raw_p is not None and str(raw_p).strip():
        # Store API v1 returns integer minor units as string (e.g. "129900" with currency_minor_unit=2)
        if isinstance(raw_p, (int, str)) and str(raw_p).isdigit() and "prices" in wc_product:
            pv = round(int(str(raw_p)) / (10 ** minor_unit), 2)
        else:
            pv = parse_price(raw_p)
    if pv is not None:
        rec.price = _mk_ev("price", raw_p, pv, SourceType.WOOCOMMERCE_API, page_url, f"{loc}.prices.price", "woocommerce.store_api", confidence=1.0)

    curr = normalize_currency(prices.get("currency_code") or prices.get("currency_symbol") or wc_product.get("currency"))
    if curr:
        rec.currency = _mk_ev("currency", prices.get("currency_code") or curr, curr, SourceType.WOOCOMMERCE_API, page_url, f"{loc}.prices.currency_code", "woocommerce.store_api", confidence=1.0)

    in_stock = wc_product.get("is_in_stock")
    if in_stock is not None:
        avail = normalize_availability(in_stock)
        if avail:
            rec.availability = _mk_ev("availability", in_stock, avail, SourceType.WOOCOMMERCE_API, page_url, f"{loc}.is_in_stock", "woocommerce.store_api", confidence=1.0)

    variations = wc_product.get("variations") or []
    if isinstance(variations, list) and variations:
        for idx, v in enumerate(variations):
            if not isinstance(v, dict):
                continue
            v_loc = f"{loc}.variations[{idx}]"
            v_id = str(v.get("id") or "").strip() or None
            v_sku = str(v.get("sku") or "").strip() or (rec.sku.normalized_value if rec.sku and len(variations) == 1 else None)
            v_gtin = str(v.get("global_unique_id") or v.get("gtin") or v.get("barcode") or "").strip() or None
            v_raw_p = v.get("price")
            v_pv = None
            if v_raw_p is not None and str(v_raw_p).strip():
                if str(v_raw_p).isdigit() and "prices" in wc_product:
                    v_pv = round(int(str(v_raw_p)) / (10 ** minor_unit), 2)
                else:
                    v_pv = parse_price(v_raw_p)
            if v_pv is None:
                v_pv = pv
            v_avail = normalize_availability(v.get("is_in_stock", in_stock if in_stock is not None else True))
            opts: dict[str, str] = {}
            for attr in v.get("attributes") or []:
                if isinstance(attr, dict) and attr.get("name") and attr.get("value"):
                    opts[str(attr["name"]).strip()] = str(attr["value"]).strip()
            v_title = " / ".join(opts.values()) if opts else str(v.get("name") or "").strip() or None
            v_ev: dict[str, EvidenceField] = {}
            if v_pv is not None:
                v_ev["price"] = _mk_ev("price", v_raw_p if v_raw_p is not None else raw_p, v_pv, SourceType.WOOCOMMERCE_API, page_url, f"{v_loc}.price", "woocommerce.store_api", confidence=1.0)
            if v_sku:
                v_ev["sku"] = _mk_ev("sku", v_sku, v_sku, SourceType.WOOCOMMERCE_API, page_url, f"{v_loc}.sku", "woocommerce.store_api", confidence=1.0)
            if v_gtin:
                gi = validate_gtin(v_gtin)
                v_ev["gtin"] = _mk_ev("gtin", v_gtin, gi["digits"] if gi["valid"] else v_gtin, SourceType.WOOCOMMERCE_API, page_url, f"{v_loc}.global_unique_id", "woocommerce.store_api", confidence=1.0 if gi["valid"] else 0.3)
            rec.variants.append(
                ExtractedVariantRecord(
                    source_type=SourceType.WOOCOMMERCE_API,
                    source_url=page_url,
                    source_locator=v_loc,
                    variant_id=v_id,
                    sku=v_sku,
                    gtin=v_gtin,
                    title=v_title,
                    price=v_pv,
                    currency=curr,
                    availability=v_avail,
                    url=rec.canonical_url,
                    options=opts,
                    evidence=v_ev,
                )
            )
            if not rec.gtin and v_gtin and "gtin" in v_ev:
                rec.gtin = v_ev["gtin"]
            if not rec.sku and v_sku and "sku" in v_ev:
                rec.sku = v_ev["sku"]
    elif rec.price or rec.sku or rec.name:
        rec.variants.append(
            ExtractedVariantRecord(
                source_type=SourceType.WOOCOMMERCE_API,
                source_url=page_url,
                source_locator=loc,
                variant_id=rec.product_id,
                sku=rec.sku.normalized_value if rec.sku else None,
                gtin=rec.gtin.normalized_value if rec.gtin else None,
                title=rec.name.normalized_value if rec.name else None,
                price=rec.price.normalized_value if rec.price else None,
                currency=rec.currency.normalized_value if rec.currency else None,
                availability=rec.availability.normalized_value if rec.availability else None,
                url=rec.canonical_url,
            )
        )

    return rec


def _extract_visible_html_record(html: str, page_url: str) -> SourceProductRecord | None:
    soup = BeautifulSoup(html, "html.parser")
    rec = SourceProductRecord(
        source_type=SourceType.VISIBLE_HTML,
        source_url=page_url,
        source_locator="document.body",
    )

    # Canonical link
    can_link = soup.find("link", rel=lambda r: r and "canonical" in (r if isinstance(r, list) else [r]))
    if can_link and can_link.get("href"):
        rec.canonical_url = normalize_url(str(can_link["href"]), page_url)

    # H1 title
    h1 = soup.find("h1")
    if h1 and h1.get_text(strip=True):
        h1_txt = h1.get_text(" ", strip=True)
        rec.name = _mk_ev("name", h1_txt, h1_txt, SourceType.VISIBLE_HTML, page_url, "h1", "bs4.h1", confidence=0.85)

    # Explicit price DOM elements (.price, [data-product-price], .product-price)
    price_el = soup.select_one("[data-product-price], .product-price, .price-item--regular, .product__price, .urunDetayFiyat, .spanFiyat")
    if price_el:
        raw_ptxt = price_el.get_text(" ", strip=True)
        pv = parse_price(raw_ptxt)
        cv = normalize_currency(raw_ptxt)
        if pv is not None:
            rec.price = _mk_ev("price", raw_ptxt, pv, SourceType.VISIBLE_HTML, page_url, "css:price_selector", "bs4.price_selector", confidence=0.85)
        if cv:
            rec.currency = _mk_ev("currency", raw_ptxt, cv, SourceType.VISIBLE_HTML, page_url, "css:price_selector", "bs4.price_selector", confidence=0.85)

    txt = visible_text(html)
    m_ship = SHIP_RE.search(txt)
    if m_ship:
        rec.shipping_details = _mk_ev(
            "shipping_details",
            m_ship.group(0),
            m_ship.group(0).strip(),
            SourceType.VISIBLE_HTML,
            page_url,
            "body:text_regex",
            "regex.shipping",
            confidence=0.75,
        )
    m_ret = RETURN_RE.search(txt)
    if m_ret:
        rec.return_policy = _mk_ev(
            "return_policy",
            m_ret.group(0),
            m_ret.group(0).strip(),
            SourceType.VISIBLE_HTML,
            page_url,
            "body:text_regex",
            "regex.return_policy",
            confidence=0.75,
        )

    if any([rec.name, rec.price, rec.shipping_details, rec.return_policy]):
        return rec
    return None


def extract_multi_source(
    html: str,
    page_url: str,
    *,
    shopify_product_json: dict[str, Any] | None = None,
    woocommerce_product_json: dict[str, Any] | None = None,
) -> MultiSourceExtractionBundle:
    """Phase 1 Multi-Source Extraction Entry Point.

    Extracts and normalizes product & variant observations across:
      1. JSON-LD (`extruct` + BS4 fallback + malformed JSON-LD detection)
      2. Microdata (`extruct`)
      3. RDFa (`extruct`)
      4. OpenGraph (`extruct` + meta fallback)
      5. Embedded JavaScript (`chompjs` on `__NEXT_DATA__`, `productDetailModel`, `ShopifyAnalytics`)
      6. Shopify Backend Product JSON (`/products.json` / `/products/{handle}.js`)
      7. WooCommerce Store API Product JSON (`/wp-json/wc/store/v1/products`)
      8. Visible HTML (`<h1>`, price selectors, shipping/return policy text)
    """
    platform = detect_platform(html)
    sig = page_signals(html)
    sha1 = hashlib.sha1(html.encode("utf-8", "ignore")).hexdigest()
    bundle = MultiSourceExtractionBundle(
        page_url=page_url,
        final_url=page_url,
        platform=platform,
        crawl_status=CrawlStatus.JS_RENDER_REQUIRED if sig["js_shell"] else CrawlStatus.OK,
        html_sha1=sha1,
        schema_apps_detected=sig["schema_apps"],
        is_js_shell=sig["js_shell"],
    )

    # Detect malformed JSON-LD blocks explicitly so silent syntax errors are caught
    soup = BeautifulSoup(html, "html.parser")
    for idx, sc in enumerate(soup.find_all("script", type=lambda t: t and "ld+json" in t.lower())):
        raw_sc = sc.get_text().strip()
        if not raw_sc:
            continue
        try:
            json.loads(raw_sc, strict=False)
        except Exception as exc:
            bundle.malformed_jsonld_blocks.append(f"script[type='application/ld+json'][{idx}]: {exc}")

    # Run extruct across json-ld, microdata, opengraph, rdfa
    base_url = get_base_url(html, page_url)
    try:
        ext_data = extruct.extract(
            html,
            base_url=base_url,
            syntaxes=["json-ld", "microdata", "opengraph", "rdfa"],
            errors="ignore",
        )
    except Exception:
        ext_data = {"json-ld": extract_ld_nodes(html), "microdata": [], "opengraph": [], "rdfa": []}

    # 1. JSON-LD records
    ld_nodes = product_nodes(ext_data.get("json-ld") or [])
    if not ld_nodes:
        # Fallback to BS4 extractor in case extruct skipped a block
        ld_nodes = product_nodes(extract_ld_nodes(html))
    for i, node in enumerate(ld_nodes):
        bundle.records.append(_parse_jsonld_product_node(node, page_url, i))

    # 2. Microdata records
    for i, item in enumerate(ext_data.get("microdata") or []):
        if isinstance(item, dict):
            m_rec = _parse_microdata_item(item, page_url, i)
            if m_rec:
                bundle.records.append(m_rec)

    # 3. OpenGraph record
    og_rec = _parse_opengraph(ext_data.get("opengraph") or [], html, page_url)
    if og_rec:
        bundle.records.append(og_rec)

    # 4. Embedded JS records (chompjs)
    js_recs = _extract_embedded_js_records(html, page_url)
    bundle.records.extend(js_recs)

    # 5. Shopify API record (if supplied)
    if isinstance(shopify_product_json, dict) and shopify_product_json:
        bundle.records.append(_parse_shopify_product_json(shopify_product_json, page_url))

    # 6. WooCommerce Store API record (if supplied)
    if isinstance(woocommerce_product_json, dict) and woocommerce_product_json:
        bundle.records.append(_parse_woocommerce_product_json(woocommerce_product_json, page_url))

    # 7. Visible HTML record
    html_rec = _extract_visible_html_record(html, page_url)
    if html_rec:
        bundle.records.append(html_rec)

    return bundle
