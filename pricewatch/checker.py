"""Check every tracked offer, record prices, and decide what's worth an alert."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from . import store
from .apis import PRE
from .fetch import Quote, fetch, store_name


def quote(url: str) -> Quote:
    for api in PRE:
        q = api(url)
        if q is not None:
            return q
    return fetch(url)


def confirmed_quote(url: str, prev: dict | None) -> Quote:
    """A >15% move vs the last reading gets fetched again; if the two disagree, keep the one
    closer to the previous price and flag it. Stops one bad page from creating a fake deal."""
    q = quote(url)
    if not (q.ok and prev and abs(q.price - prev["p"]) / prev["p"] > 0.15):
        return q
    q2 = quote(url)
    if q2.ok and abs(q2.price - q.price) / q.price < 0.01:
        return q2
    keep = min((x for x in (q, q2) if x.ok), key=lambda x: abs(x.price - prev["p"]))
    keep.extra["unconfirmed"] = True
    return keep


def latest(points: list) -> dict | None:
    return points[-1] if points else None


def record(hist: dict, url: str, q: Quote, t: str) -> None:
    pts = hist.setdefault(url, [])
    pt = {"t": t, "p": round(q.price, 2), "s": q.in_stock}
    # Keep the series as a step function: a run of identical readings only needs its first and last point.
    if len(pts) >= 2 and pts[-1]["p"] == pts[-2]["p"] == pt["p"] and pts[-1]["s"] == pts[-2]["s"] == pt["s"]:
        pts[-1]["t"] = t
    else:
        pts.append(pt)


def apply_quote(item: dict, offer: dict, q: Quote, hist: dict, t: str) -> None:
    offer["store"] = q.store or store_name(offer["url"])
    offer["checked"] = t
    offer["error"] = q.error if not q.ok else ""
    if q.ok:
        offer["ok"] = t
        offer["source"] = q.source
        offer["title"] = q.title[:160] or offer.get("title", "")
        if q.extra.get("regular"):
            offer["regular"] = q.extra["regular"]
        record(hist, offer["url"], q, t)
        if not item.get("image") and q.image.startswith("https://"):
            item["image"] = q.image


def item_best(item: dict, hist: dict) -> tuple[float, dict] | None:
    best = None
    for o in item["offers"]:
        pt = latest(hist.get(o["url"], []))
        if pt and pt["s"] is not False and (best is None or pt["p"] < best[0]):
            best = (pt["p"], o)
    return best


def all_time_low(item: dict, hist: dict) -> float | None:
    ps = [pt["p"] for o in item["offers"] for pt in hist.get(o["url"], [])]
    return min(ps) if ps else None


def alerts_for(item: dict, hist: dict, settings: dict, before: dict) -> list[str]:
    """before = {url: previous latest point} captured ahead of this check."""
    reasons = []
    best = item_best(item, hist)
    if not best:
        return reasons
    price, offer = best
    tgt = item.get("target")
    if tgt and price <= tgt:
        reasons.append(f"at/under your ${tgt:g} target")
    for o in item["offers"]:
        prev, cur = before.get(o["url"]), latest(hist.get(o["url"], []))
        if prev and cur and cur["s"] is not False:
            if cur["p"] <= prev["p"] * (1 - settings["drop_pct"] / 100):
                reasons.append(f"{o['store']} dropped {100 * (1 - cur['p'] / prev['p']):.0f}% (${prev['p']:g} → ${cur['p']:g})")
            elif prev["s"] is False:
                reasons.append(f"back in stock at {o['store']}")
    older = [pt["p"] for o in item["offers"] for pt in hist.get(o["url"], [])[:-1]]
    if len(older) >= 3 and price < min(older):
        reasons.append("lowest price seen")
    if not reasons:
        return reasons
    last = item.get("last_alert")
    if last and price > last["price"] * (1 - settings["realert_pct"] / 100) and not any("back in stock" in r for r in reasons):
        return []   # already told you about this price
    item["last_alert"] = {"price": price, "t": store.now()}
    return reasons


def check(only: list[str] | None = None, workers: int = 4) -> list[dict]:
    wl, hist = store.load(), store.history()
    t = store.now()
    items = [it for it in wl["items"] if not only or it["id"] in only]
    jobs = [(it, o) for it in items for o in it["offers"] if not o.get("manual")]
    before = {o["url"]: latest(hist.get(o["url"], [])) for it in items for o in it["offers"]}
    with ThreadPoolExecutor(workers) as ex:
        quotes = list(ex.map(lambda j: confirmed_quote(j[1]["url"], before.get(j[1]["url"])), jobs))
    for (it, o), q in zip(jobs, quotes):
        apply_quote(it, o, q, hist, t)
        if not q.ok:
            store.log_error(f"{it['id']} {o['url']}: {q.error}")
    deals = []
    for it in items:
        reasons = alerts_for(it, hist, wl["settings"], before)
        if reasons:
            price, offer = item_best(it, hist)
            deals.append({"item": it, "price": price, "offer": offer, "reasons": reasons})
    wl["updated"] = t
    store.save(wl)
    store.save_history(hist)
    return deals


def manual_record(item: dict, url: str, price: float, in_stock: bool | None) -> None:
    """For stores that block automated checks: Claude (or you) reads the price in Chrome and records it."""
    wl, hist = store.load(), store.history()
    it = next(i for i in wl["items"] if i["id"] == item["id"])
    o = next((o for o in it["offers"] if o["url"] == url), None)
    if o is None:
        o = {"url": url, "store": store_name(url)}
        it["offers"].append(o)
    t = store.now()
    apply_quote(it, o, Quote(url=url, store=o["store"], price=price, in_stock=in_stock, source="browser"), hist, t)
    store.save(wl)
    store.save_history(hist)
