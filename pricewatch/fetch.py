"""Fetch a product page and pull out its current price.

Works on most stores without per-site code: it reads schema.org Product/Offer data (JSON-LD or
microdata) and price meta tags, which nearly every retailer publishes for Google Shopping.
A few big stores that hide prices in app state get small extra patterns.
"""
from __future__ import annotations

import html as htmllib
import json
import re
from dataclasses import dataclass, field
from urllib.parse import urlparse

try:
    from curl_cffi import requests as _http  # impersonates Chrome's TLS fingerprint; gets past most bot walls
    _IMPERSONATE = {"impersonate": "chrome"}
except ImportError:  # pragma: no cover
    import requests as _http  # type: ignore
    _IMPERSONATE = {}

HEADERS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}


@dataclass
class Quote:
    url: str
    store: str
    price: float | None = None
    currency: str = "USD"
    title: str = ""
    image: str = ""
    in_stock: bool | None = None
    source: str = ""          # which extractor found the price
    error: str = ""
    extra: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return self.price is not None


def store_name(url: str) -> str:
    host = urlparse(url).netloc.lower()
    host = re.sub(r"^(www|smile|m|shop|store)\.", "", host)
    known = {"amazon": "Amazon", "bestbuy": "Best Buy", "walmart": "Walmart", "target": "Target",
             "newegg": "Newegg", "bhphotovideo": "B&H", "costco": "Costco", "ebay": "eBay",
             "homedepot": "Home Depot", "lowes": "Lowe's", "rei": "REI", "nordstrom": "Nordstrom",
             "apple": "Apple", "adorama": "Adorama", "microcenter": "Micro Center", "macys": "Macy's",
             "kohls": "Kohl's", "wayfair": "Wayfair", "ikea": "IKEA", "samsclub": "Sam's Club",
             "staples": "Staples", "dell": "Dell", "lenovo": "Lenovo", "samsung": "Samsung",
             "aliexpress": "AliExpress", "temu": "Temu", "etsy": "Etsy", "zappos": "Zappos",
             "backcountry": "Backcountry", "dickssportinggoods": "Dick's", "sephora": "Sephora",
             "ulta": "Ulta", "chewy": "Chewy", "gamestop": "GameStop", "bambulab": "Bambu Lab"}
    root = host.split(".")[-2] if host.count(".") >= 1 else host
    return known.get(root, host)


def _num(v) -> float | None:
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v) if v > 0 else None
    s = str(v).strip().replace(" ", "")
    m = re.search(r"\d[\d,]*(?:\.\d+)?", s)
    if not m:
        return None
    try:
        f = float(m.group(0).replace(",", ""))
    except ValueError:
        return None
    return f if f > 0 else None


def _walk(node):
    if isinstance(node, dict):
        yield node
        for v in node.values():
            yield from _walk(v)
    elif isinstance(node, list):
        for v in node:
            yield from _walk(v)


def _types(d: dict) -> set[str]:
    t = d.get("@type", [])
    return {x.split("/")[-1].lower() for x in ([t] if isinstance(t, str) else t if isinstance(t, list) else [])}


def _stock(av) -> bool | None:
    if not av:
        return None
    s = str(av).lower()
    if any(k in s for k in ("outofstock", "soldout", "discontinued")):
        return False
    if any(k in s for k in ("instock", "limitedavailability", "onlineonly", "preorder", "instoreonly")):
        return True
    return None


def _jsonld(page: str, q: Quote) -> bool:
    for raw in re.findall(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', page, re.S | re.I):
        try:
            data = json.loads(htmllib.unescape(raw.strip()) if raw.strip().startswith("{&") else raw.strip())
        except Exception:
            try:
                data = json.loads(re.sub(r"[\x00-\x1f]", " ", raw.strip()))
            except Exception:
                continue
        products = [d for d in _walk(data) if _types(d) & {"product", "productgroup", "individualproduct"}]
        for p in products:
            offers = p.get("offers")
            if not offers and isinstance(p.get("hasVariant"), list):
                offers = [v.get("offers") for v in p["hasVariant"] if isinstance(v, dict)]
            prices = []
            for o in _walk(offers or []):
                if not (_types(o) & {"offer", "aggregateoffer"} or "price" in o or "lowPrice" in o):
                    continue
                spec = o.get("priceSpecification")
                if isinstance(spec, list):
                    spec = spec[0] if spec else None
                price = _num(o.get("price")) or _num(o.get("lowPrice")) or _num((spec or {}).get("price"))
                if price:
                    prices.append((price, o.get("priceCurrency") or (spec or {}).get("priceCurrency"), _stock(o.get("availability"))))
            if prices:
                in_stock = [p for p in prices if p[2] is not False] or prices
                price, cur, stock = min(in_stock, key=lambda x: x[0])
                q.price, q.currency, q.in_stock, q.source = price, cur or q.currency, stock, "json-ld"
                q.title = q.title or str(p.get("name") or "")
                img = p.get("image")
                img = img[0] if isinstance(img, list) and img else img
                if isinstance(img, dict):
                    img = img.get("url") or img.get("contentUrl")
                q.image = q.image or (img if isinstance(img, str) else "")
                return True
    return False


def _meta(page: str, *names: str) -> str:
    for n in names:
        m = (re.search(rf'<meta[^>]+(?:property|name|itemprop)=["\']{re.escape(n)}["\'][^>]*content=["\']([^"\']*)', page, re.I)
             or re.search(rf'<meta[^>]+content=["\']([^"\']*)["\'][^>]*(?:property|name|itemprop)=["\']{re.escape(n)}["\']', page, re.I))
        if m:
            return htmllib.unescape(m.group(1))
    return ""


def _metatags(page: str, q: Quote) -> bool:
    price = _num(_meta(page, "product:price:amount", "og:price:amount", "price", "twitter:data1"))
    if not price:
        m = re.search(r'itemprop=["\']price["\'][^>]*content=["\']([\d.,]+)', page, re.I)
        price = _num(m.group(1)) if m else None
    if price:
        q.price, q.source = price, "meta"
        q.currency = _meta(page, "product:price:currency", "og:price:currency", "priceCurrency") or q.currency
        q.in_stock = q.in_stock if q.in_stock is not None else _stock(_meta(page, "product:availability", "og:availability"))
        return True
    return False


# Stores whose server HTML keeps the live price in app state instead of (or as well as) schema.org.
SITE_PATTERNS = {
    "Amazon": [r'data-pricetopay-label[^>]*class="aok-offscreen">\s*\$([\d,]+\.\d\d)',
               r'priceToPay[^>]*>\s*\$([\d,]+\.\d\d)',
               r'class="a-price[^"]*priceToPay[^"]*"[^>]*>\s*<span class="a-offscreen">\s*\$?([\d,]+\.\d\d)',
               r'id="corePrice(?:Display_desktop|_feature)_div".{0,2000}?<span class="a-offscreen">\s*\$?([\d,]+\.\d\d)',
               r'"priceAmount":\s*([\d.]+)',
               r'id="priceblock_(?:ourprice|dealprice)"[^>]*>\s*\$?([\d,]+\.\d\d)'],
    "Best Buy": [r'"customerPrice":\s*([\d.]+)', r'"currentPrice":\s*([\d.]+)'],
    "Target": [r'\\?"current_retail\\?":\s*([\d.]+)', r'\\?"formatted_current_price\\?":\s*\\?"\$([\d.,]+)'],
    "Newegg": [r'"FinalPrice":\s*([\d.]+)'],
    "Costco": [r'"finalOnlinePrice"\s*:\s*"?([\d.]+)'],
    "Home Depot": [r'"value":\s*([\d.]+),\s*"original"'],
}


def _site(page: str, q: Quote) -> bool:
    for pat in SITE_PATTERNS.get(q.store, []):
        m = re.search(pat, page, re.S)
        if m and _num(m.group(1)):
            q.price, q.source = _num(m.group(1)), "site"
            return True
    return False


def _title(page: str) -> str:
    t = _meta(page, "og:title", "twitter:title")
    if not t:
        m = re.search(r"<title[^>]*>(.*?)</title>", page, re.S | re.I)
        t = htmllib.unescape(m.group(1)) if m else ""
    t = re.sub(r"\s+", " ", t).strip()
    t = re.sub(r"^Amazon\.com\s*:\s*", "", t)
    t = re.sub(r"\s*:\s*[A-Z][\w &,]+$", "", t) if "amazon" in page[:3000].lower() else t
    return re.sub(r"\s*[:|\-–]\s*(Amazon\.com|Best Buy|Walmart\.com|Target|Newegg\.com|Costco|B&H Photo).*$", "", t, flags=re.I)[:200]


def _walmart(page: str, q: Quote) -> bool:
    """Walmart's page state holds the main product at props.pageProps.initialData.data.product.
    Carousels and other sellers' offers also contain "currentPrice", so never take the first regex hit."""
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', page, re.S)
    if not m:
        return False
    try:
        prod = json.loads(m.group(1))["props"]["pageProps"]["initialData"]["data"]["product"]
    except Exception:
        return False
    pi = prod.get("priceInfo") or {}
    price = _num((pi.get("currentPrice") or {}).get("price"))
    if not price:
        return False
    q.price, q.source = price, "walmart-state"
    st = prod.get("availabilityStatus")
    q.in_stock = True if st == "IN_STOCK" else False if st == "OUT_OF_STOCK" else None
    q.title = prod.get("name") or q.title
    img = (prod.get("imageInfo") or {}).get("thumbnailUrl") or ""
    q.image = img if img.startswith("https://") else q.image
    was = _num((pi.get("wasPrice") or {}).get("price"))
    if was and was > price:
        q.extra["regular"] = was
    return True


def parse(page: str, url: str) -> Quote:
    q = Quote(url=url, store=store_name(url))
    blocked = re.search(r"captcha|robot check|access denied|are you a human|px-captcha|request unsuccessful", page[:20000], re.I)
    # Site patterns first for stores where schema.org can be stale or list-price only.
    if q.store == "Walmart" and _walmart(page, q):
        pass
    elif q.store in ("Amazon", "Best Buy", "Target"):
        _site(page, q) or _jsonld(page, q) or _metatags(page, q)
    else:
        _jsonld(page, q) or _metatags(page, q) or _site(page, q)
    if q.store == "Amazon" and q.in_stock is None:
        m = re.search(r'id="availability"[^>]*>(.{0,600}?)</div>', page, re.S)
        avail = re.sub(r"<[^>]+>|\s+", " ", m.group(1)).lower() if m else ""
        if "in stock" in avail or "left in stock" in avail or re.search(r'id="(add-to-cart-button|buy-now-button)"', page):
            q.in_stock = True
        elif "unavailable" in avail or "out of stock" in avail:
            q.in_stock = False
    if q.store == "Walmart" and q.in_stock is None:
        m = re.search(r'"availabilityStatus":"(IN_STOCK|OUT_OF_STOCK)"', page)
        q.in_stock = (m.group(1) == "IN_STOCK") if m else None
    q.title = q.title or _title(page)
    q.title = htmllib.unescape(q.title).strip()
    q.image = q.image or _meta(page, "og:image")
    if not q.ok:
        geo = re.search(r'id="glow-ingress-line2"[^>]*>\s*([^<]+?)\s*<', page) if q.store == "Amazon" else None
        if geo and not re.search(r"\d{5}|United States", geo.group(1)):
            q.error = f"Amazon thinks you're in {geo.group(1)} (VPN?) and hides the price"
        else:
            q.error = "blocked by the store (bot check)" if blocked else "no price found on page"
    return q


def fetch(url: str, timeout: int = 25) -> Quote:
    try:
        r = _http.get(url, headers=HEADERS, timeout=timeout, allow_redirects=True, **_IMPERSONATE)
    except Exception as e:  # network, TLS, timeout
        return Quote(url=url, store=store_name(url), error=f"fetch failed: {type(e).__name__}: {str(e)[:120]}")
    if r.status_code >= 400:
        return Quote(url=url, store=store_name(url), error=f"HTTP {r.status_code}" + (" (bot check)" if r.status_code in (403, 429, 503) else ""))
    q = parse(r.text, url)
    if not q.ok:
        from .apis import shopify
        q = shopify(url, r.text) or q
    q.extra["final_url"] = str(r.url)
    return q
