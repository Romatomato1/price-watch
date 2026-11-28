"""Watchlist + price history, kept as small JSON files in data/ so git diffs stay readable."""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
HOME = Path(os.environ.get("PRICEWATCH_HOME", REPO / "data"))
WATCHLIST = HOME / "watchlist.json"
HISTORY = HOME / "history.json"
LOGS = HOME / "errors.log"
# Kept outside the repo because the repo (and its dashboard) is public.
SECRETS = Path(os.environ.get("PRICEWATCH_SECRETS", Path.home() / ".pricewatch" / "secrets.json"))

DEFAULT_SETTINGS = {
    "drop_pct": 10,          # alert when an offer drops this % below its previous price
    "realert_pct": 3,        # re-alert on the same item only if it's at least this % cheaper than the last alert
    "toast": True,
}


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _read(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf8"))
    except FileNotFoundError:
        return default


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf8")
    tmp.replace(path)


def load() -> dict:
    wl = _read(WATCHLIST, {"items": [], "settings": {}})
    wl["settings"] = {**DEFAULT_SETTINGS, **wl.get("settings", {})}
    return wl


def save(wl: dict) -> None:
    _write(WATCHLIST, wl)


def history() -> dict:
    return _read(HISTORY, {})


def save_history(h: dict) -> None:
    _write(HISTORY, h)


def secrets() -> dict:
    """bestbuy_api_key, ntfy_topic. Env vars BESTBUY_API_KEY / NTFY_TOPIC override."""
    s = _read(SECRETS, {})
    for k in ("bestbuy_api_key", "ntfy_topic"):
        if os.environ.get(k.upper()):
            s[k] = os.environ[k.upper()]
    return s


def set_secret(key: str, value: str) -> None:
    s = _read(SECRETS, {})
    s[key] = value
    _write(SECRETS, s)


def slug(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s[:40].rstrip("-") or "item"


def find(wl: dict, key: str) -> dict:
    key_l = key.lower()
    for it in wl["items"]:
        if it["id"] == key_l:
            return it
    hits = [it for it in wl["items"] if key_l in it["id"] or key_l in it["name"].lower()]
    if len(hits) == 1:
        return hits[0]
    raise SystemExit(f"No single item matches '{key}'" + (f": {[h['id'] for h in hits]}" if hits else ""))


def log_error(msg: str) -> None:
    HOME.mkdir(parents=True, exist_ok=True)
    with LOGS.open("a", encoding="utf8") as f:
        f.write(f"{now()} {msg}\n")
