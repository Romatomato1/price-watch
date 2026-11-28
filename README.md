# price-watch

Track a product's price across several stores and get pinged when it's a deal.

**Dashboard:** https://romatomato1.github.io/price-watch/. It's rebuilt after every check: chart, best current price, and a per-store table.

## How it works
- **Give Claude a product URL** (`/prices track <url>`). Claude identifies the exact product (model number or UPC), searches other stores for the same item, and adds every listing it finds.
- **Prices are read** from each store's product page using schema.org / meta tags, which works on most stores. A few stores get special handling:
  - Amazon, Walmart: page patterns
  - Target: its public product API
  - Shopify stores: `/products/<handle>.js`
  - Best Buy: the official API, if you add a free key
- **Stores that block bots** (B&H, REI, Newegg, eBay, Costco) are marked `manual`. When you run `/prices`, Claude reads them in your Chrome and records them with `record`.
- **Schedule:** the Windows task `PriceWatch` runs at 9:00 and 19:00. It checks, alerts, commits `data/` + `docs/`, and pushes. GitHub Pages serves `docs/`.
- **Alerts** (Windows toast, plus optional ntfy.sh push) fire when:
  - the best in-stock price is at or under your target
  - a listing drops ≥ `drop_pct`% (10) since the last check
  - it's the lowest price seen
  - a listing comes back in stock

  The same item re-alerts only when the price is ≥3% lower than the last alert.

## CLI
```
python -m pricewatch quote <url>                         # test one URL
python -m pricewatch add <url> [<url>...] --name "X" --target 150
python -m pricewatch add-offer <item> <url> [--manual]
python -m pricewatch record <item> <url> 139.99 --stock yes
python -m pricewatch target <item> 140
python -m pricewatch rm <item> [--url <url>]
python -m pricewatch list [--json] | history <item>
python -m pricewatch check [<item>...] [--push] [--open]
python -m pricewatch publish                             # rebuild + push dashboard
python -m pricewatch secret bestbuy_api_key <KEY>        # stored in ~/.pricewatch/secrets.json, not the repo
python -m pricewatch secret ntfy_topic <topic>
```
Setup: `pip install curl_cffi`, then `powershell -File install-task.ps1` (`-Remove` deletes the task).
Data: `data/watchlist.json` (items, listings, settings) and `data/history.json` (price points per URL). Failures go to `data/errors.log` (git-ignored).

The repo is public because free GitHub Pages requires it, so anything you track is visible. Secrets never live in the repo.
