"""Store APIs for sites that block page scraping. Each returns a Quote or None (not applicable)."""
from __future__ import annotations

import os
import re
from urllib.parse import urlparse

from .fetch import Quote, _IMPERSONATE, _http, store_name

TARGET_KEY = "9f36aeafbe60771e321a7cc95a78140772ab3e96"  # public key Target's own web app sends


def target(url: str) -> Quote | None:
    m = re.search(r"/A-(\d+)", url)
    if "target.com" not in url or not m:
        return None
    q = Quote(url=url, store="Target")
    try:
        d = _http.get("https://redsky.target.com/redsky_aggregations/v1/web/pdp_client_v1",
                      params={"key": TARGET_KEY, "tcin": m.group(1), "pricing_store_id": "3991"},
                      timeout=20, **_IMPERSONATE).json()
        p = d["data"]["product"]
        q.price = float(p["price"]["current_retail"])
        q.title = re.sub(r"&#\d+;", "", p["item"]["product_description"]["title"])
        q.image = (p["item"].get("enrichment", {}).get("images", {}) or {}).get("primary_image_url", "")
        q.source = "target-api"
        if p["price"].get("reg_retail"):
            q.extra["regular"] = p["price"]["reg_retail"]
    except Exception as e:
        q.error = f"Target API: {type(e).__name__}"
    return q


def bestbuy(url: str) -> Quote | None:
    m = re.search(r"skuId=(\d+)|/(\d{6,8})\.p", url)
    key = os.environ.get("BESTBUY_API_KEY") or _cfg_key("bestbuy_api_key")
    if "bestbuy.com" not in url or not m:
        return None
    q = Quote(url=url, store="Best Buy")
    if not key:
        q.error = "Best Buy blocks scraping; add a free API key (developer.bestbuy.com) or check it in Chrome"
        return q
    sku = m.group(1) or m.group(2)
    try:
        d = _http.get(f"https://api.bestbuy.com/v1/products/{sku}.json",
                      params={"apiKey": key, "show": "salePrice,regularPrice,name,onlineAvailability,image"},
                      timeout=20).json()
        q.price, q.title, q.image = float(d["salePrice"]), d["name"], d.get("image", "")
        q.in_stock, q.source = bool(d.get("onlineAvailability")), "bestbuy-api"
        q.extra["regular"] = d.get("regularPrice")
    except Exception as e:
        q.error = f"Best Buy API: {type(e).__name__}"
    return q


def shopify(url: str, page: str) -> Quote | None:
    """Any Shopify store (most DTC brands) serves product JSON at /products/<handle>.js."""
    if "cdn.shopify.com" not in page and "Shopify.theme" not in page:
        return None
    m = re.search(r"/products/([^/?#]+)", urlparse(url).path)
    if not m:
        return None
    base = f"{urlparse(url).scheme}://{urlparse(url).netloc}"
    variant = re.search(r"variant=(\d+)", url)
    try:
        d = _http.get(f"{base}/products/{m.group(1)}.js", timeout=20, **_IMPERSONATE).json()
    except Exception:
        return None
    vs = d.get("variants") or []
    v = next((x for x in vs if variant and str(x.get("id")) == variant.group(1)), None) \
        or min((x for x in vs if x.get("available")), key=lambda x: x["price"], default=vs[0] if vs else None)
    if not v:
        return None
    return Quote(url=url, store=store_name(url), price=v["price"] / 100, title=d.get("title", ""),
                 image=("https:" + d["featured_image"]) if str(d.get("featured_image", "")).startswith("//") else d.get("featured_image") or "",
                 in_stock=bool(v.get("available")), source="shopify")


def _cfg_key(name: str) -> str:
    from .store import secrets
    return secrets().get(name, "")


PRE = [target, bestbuy]   # tried before the page fetch
