"""price-watch CLI.  python -m pricewatch <command> ..."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import date

from . import checker, notify, report, store
from .fetch import store_name

SITE = "https://romatomato1.github.io/price-watch/"


def _out(obj) -> None:
    print(json.dumps(obj, indent=1, ensure_ascii=False))


def cmd_quote(a):
    q = checker.quote(a.url)
    _out({"store": q.store, "price": q.price, "currency": q.currency, "in_stock": q.in_stock,
          "title": q.title, "source": q.source, "error": q.error, "image": q.image})


def cmd_add(a):
    wl = store.load()
    name = a.name
    first = None
    if not name:
        first = checker.quote(a.urls[0])
        name = first.title or store_name(a.urls[0])
    iid = store.slug(a.id or name)
    if any(i["id"] == iid for i in wl["items"]):
        raise SystemExit(f"'{iid}' already exists; use add-offer")
    wl["items"].append({"id": iid, "name": name, "target": a.target, "added": date.today().isoformat(),
                        "notes": a.notes or "", "offers": [{"url": u, "store": store_name(u)} for u in a.urls]})
    store.save(wl)
    print(f"Added {iid}: {name} ({len(a.urls)} listing(s))")
    if not a.no_check:
        _check([iid], quiet=True)


def cmd_add_offer(a):
    wl = store.load()
    it = store.find(wl, a.item)
    known = {o["url"] for o in it["offers"]}
    new = [u for u in a.urls if u not in known]
    it["offers"] += [{"url": u, "store": store_name(u), **({"manual": True} if a.manual else {})} for u in new]
    store.save(wl)
    print(f"{it['id']}: +{len(new)} listing(s)")
    if new and not a.no_check and not a.manual:
        _check([it["id"]], quiet=True)


def cmd_rm(a):
    wl = store.load()
    it = store.find(wl, a.item)
    if a.url:
        it["offers"] = [o for o in it["offers"] if o["url"] != a.url]
        print(f"Removed listing from {it['id']}")
    else:
        wl["items"].remove(it)
        print(f"Removed {it['id']}")
    store.save(wl)
    report.build()


def cmd_target(a):
    wl = store.load()
    it = store.find(wl, a.item)
    it["target"] = a.price
    it.pop("last_alert", None)
    store.save(wl)
    report.build()
    print(f"{it['id']} target = ${a.price:g}")


def cmd_record(a):
    wl = store.load()
    it = store.find(wl, a.item)
    stock = {"yes": True, "no": False}.get(a.stock)
    checker.manual_record(it, a.url, a.price, stock)
    report.build()
    print(f"Recorded ${a.price:g} for {it['id']} at {store_name(a.url)}")


def cmd_list(a):
    wl, hist = store.load(), store.history()
    rows = []
    for it in wl["items"]:
        best = checker.item_best(it, hist)
        rows.append({"id": it["id"], "name": it["name"], "target": it.get("target"),
                     "best": best[0] if best else None, "best_store": best[1]["store"] if best else None,
                     "low": checker.all_time_low(it, hist),
                     "offers": [{"store": o.get("store"), "url": o["url"],
                                 "price": (hist.get(o["url"]) or [{}])[-1].get("p"),
                                 "in_stock": (hist.get(o["url"]) or [{}])[-1].get("s"),
                                 "checked": o.get("checked"), "error": o.get("error") or None,
                                 "manual": o.get("manual", False)} for o in it["offers"]]})
    _out(rows) if a.json else _table(rows)


def _table(rows):
    if not rows:
        print("Nothing tracked yet.  python -m pricewatch add <url> [--target N]")
    for r in rows:
        tgt = f"  target ${r['target']:g}" if r["target"] else ""
        best = f"${r['best']:g} @ {r['best_store']}" if r["best"] else "no price yet"
        print(f"\n{r['id']}  —  {r['name'][:70]}\n  best {best}{tgt}  low ${r['low'] or 0:g}")
        for o in r["offers"]:
            p = f"${o['price']:g}" if o["price"] else "—"
            print(f"    {o['store'][:14]:14} {p:>10}  {'OUT ' if o['in_stock'] is False else ''}{o['error'] or ''}")


def cmd_history(a):
    wl, hist = store.load(), store.history()
    it = store.find(wl, a.item)
    _out({o.get("store", o["url"]): hist.get(o["url"], []) for o in it["offers"]})


def _check(only=None, quiet=False, push=False):
    deals = checker.check(only)
    out = report.build()
    sec = store.secrets()
    settings = store.load()["settings"]
    for d in deals:
        title = f"{d['item']['name'][:60]} — ${d['price']:g} at {d['offer']['store']}"
        body = "; ".join(d["reasons"])
        if settings.get("toast", True):
            notify.toast(title, body, d["offer"]["url"])
        if sec.get("ntfy_topic"):
            notify.ntfy(sec["ntfy_topic"], title, body, d["offer"]["url"])
    if push:
        publish()
    if not quiet or deals:
        for d in deals:
            print(f"DEAL {d['item']['id']}: ${d['price']:g} at {d['offer']['store']} — {'; '.join(d['reasons'])}")
        if not deals:
            print("No new deals.")
        print(f"Dashboard: {out}")
    return deals


def cmd_check(a):
    _check([store.find(store.load(), i)["id"] for i in a.item] or None, quiet=a.quiet, push=a.push)
    if a.open:
        import webbrowser
        webbrowser.open((store.REPO / "docs" / "index.html").as_uri())


def publish() -> None:
    """Commit data/ + docs/ and push, so GitHub Pages serves the new dashboard."""
    git = ["git", "-C", str(store.REPO)]
    subprocess.run(git + ["add", "data/watchlist.json", "data/history.json", "docs"], capture_output=True)
    if subprocess.run(git + ["diff", "--cached", "--quiet"]).returncode == 0:
        return
    subprocess.run(git + ["commit", "-q", "-m", f"Price check {date.today().isoformat()}"], capture_output=True)
    r = subprocess.run(git + ["push", "-q"], capture_output=True, text=True)
    if r.returncode:
        store.log_error(f"git push failed: {r.stderr.strip()[:300]}")


def cmd_publish(a):
    report.build()
    publish()
    print(SITE)


def cmd_secret(a):
    store.set_secret(a.key, a.value)
    print(f"Saved {a.key} to {store.SECRETS}")


def main(argv=None):
    p = argparse.ArgumentParser(prog="pricewatch")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("quote", help="fetch one URL and print what was found"); s.add_argument("url"); s.set_defaults(f=cmd_quote)
    s = sub.add_parser("add", help="track a product (one or more store URLs for the same thing)")
    s.add_argument("urls", nargs="+"); s.add_argument("--name"); s.add_argument("--id"); s.add_argument("--target", type=float)
    s.add_argument("--notes"); s.add_argument("--no-check", action="store_true"); s.set_defaults(f=cmd_add)
    s = sub.add_parser("add-offer", help="add more store listings to an item")
    s.add_argument("item"); s.add_argument("urls", nargs="+"); s.add_argument("--manual", action="store_true",
                   help="store blocks automated checks; price gets recorded with `record`")
    s.add_argument("--no-check", action="store_true"); s.set_defaults(f=cmd_add_offer)
    s = sub.add_parser("rm", help="stop tracking an item (or one listing with --url)"); s.add_argument("item"); s.add_argument("--url"); s.set_defaults(f=cmd_rm)
    s = sub.add_parser("target", help="set the alert price"); s.add_argument("item"); s.add_argument("price", type=float); s.set_defaults(f=cmd_target)
    s = sub.add_parser("record", help="record a price read by hand / in the browser")
    s.add_argument("item"); s.add_argument("url"); s.add_argument("price", type=float); s.add_argument("--stock", choices=["yes", "no"])
    s.set_defaults(f=cmd_record)
    s = sub.add_parser("list"); s.add_argument("--json", action="store_true"); s.set_defaults(f=cmd_list)
    s = sub.add_parser("history"); s.add_argument("item"); s.set_defaults(f=cmd_history)
    s = sub.add_parser("check", help="check prices now"); s.add_argument("item", nargs="*")
    s.add_argument("--quiet", action="store_true"); s.add_argument("--push", action="store_true", help="commit + push the dashboard")
    s.add_argument("--open", action="store_true"); s.set_defaults(f=cmd_check)
    s = sub.add_parser("publish", help="rebuild + push the dashboard"); s.set_defaults(f=cmd_publish)
    s = sub.add_parser("secret", help="save bestbuy_api_key / ntfy_topic outside the repo")
    s.add_argument("key", choices=["bestbuy_api_key", "ntfy_topic"]); s.add_argument("value"); s.set_defaults(f=cmd_secret)
    a = p.parse_args(argv)
    try:
        a.f(a)
    except SystemExit:
        raise
    except Exception as e:
        store.log_error(f"{a.cmd}: {type(e).__name__}: {e}")
        raise


if __name__ == "__main__":
    if sys.stdout is None:  # pythonw (scheduled task) has no console
        import os
        sys.stdout = sys.stderr = open(os.devnull, "w")
    else:
        sys.stdout.reconfigure(encoding="utf-8")
    main()
