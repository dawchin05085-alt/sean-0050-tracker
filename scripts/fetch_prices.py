"""Fetch latest Taiwan stock prices for every holding and update data/prices.json.

Runs in GitHub Actions (no third-party packages needed).
- Live / intraday price: TWSE MIS API
- Daily closes (history for the chart): TWSE STOCK_DAY (listed) / TPEx (OTC)
"""
import json
import os
import time
import urllib.request
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOLDINGS = os.path.join(ROOT, "data", "holdings.json")
PRICES = os.path.join(ROOT, "data", "prices.json")
TW = timezone(timedelta(hours=8))
UA = {"User-Agent": "Mozilla/5.0 (stock-tracker; GitHub Actions)"}
HISTORY_MONTHS = 6


def get_json(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def num(v):
    try:
        f = float(str(v).replace(",", "").split("_")[0])
        return f if f > 0 else None
    except (ValueError, TypeError):
        return None


def live_quote(code, market):
    ex = "otc" if market == "otc" else "tse"
    d = get_json(f"https://mis.twse.com.tw/stock/api/getStockInfo.jsp?ex_ch={ex}_{code}.tw&json=1&delay=0")
    q = d["msgArray"][0]
    last = num(q.get("z"))
    if last is None:  # no trade in this snapshot: use mid of best bid/ask
        bid, ask = num(q.get("b")), num(q.get("a"))
        last = round((bid + ask) / 2, 2) if bid and ask else (bid or ask)
    return {
        "price": last,
        "prev_close": num(q.get("y")),
        "open": num(q.get("o")),
        "high": num(q.get("h")),
        "low": num(q.get("l")),
        "date": q.get("d"),
        "time": q.get("t") or q.get("%"),
    }


def month_closes(code, market, y, m):
    out = {}
    if market == "otc":
        roc = f"{y - 1911}/{m:02d}"
        d = get_json(f"https://www.tpex.org.tw/web/stock/aftertrading/daily_trading_info/st43_result.php?l=zh-tw&d={roc}&stkno={code}")
        rows = d.get("aaData") or (d.get("tables") or [{}])[0].get("data", [])
        close_idx = 6
    else:
        d = get_json(f"https://www.twse.com.tw/exchangeReport/STOCK_DAY?response=json&date={y}{m:02d}01&stockNo={code}")
        rows = d.get("data") or []
        close_idx = 6
    for r in rows:
        ry, rm, rd = (int(x) for x in r[0].split("/"))
        c = num(r[close_idx])
        if c:
            out[f"{ry + 1911}-{rm:02d}-{rd:02d}"] = c
    return out


def main():
    cfg = json.load(open(HOLDINGS, encoding="utf-8"))
    old = json.load(open(PRICES, encoding="utf-8")) if os.path.exists(PRICES) else {}
    now = datetime.now(TW)
    result = {"updated_at": now.isoformat(timespec="seconds"), "quotes": {}}

    for h in cfg["holdings"]:
        code, market = h["code"], h.get("market", "tse")
        prev = old.get("quotes", {}).get(code, {})
        history = dict(prev.get("history", {}))

        # Backfill / refresh recent months of daily closes
        months = HISTORY_MONTHS if len(history) < 20 else 2
        y, m = now.year, now.month
        for _ in range(months):
            try:
                history.update(month_closes(code, market, y, m))
            except Exception as e:  # keep going with what we have
                print(f"[warn] history {code} {y}-{m}: {e}")
            m -= 1
            if m == 0:
                y, m = y - 1, 12
            time.sleep(1)

        try:
            q = live_quote(code, market)
        except Exception as e:
            print(f"[warn] live {code}: {e}")
            q = {k: prev.get(k) for k in ("price", "prev_close", "open", "high", "low", "date", "time")}

        if q.get("price") and q.get("date"):
            d = q["date"]
            history[f"{d[:4]}-{d[4:6]}-{d[6:]}"] = q["price"]

        q["history"] = dict(sorted(history.items())[-260:])
        result["quotes"][code] = q
        print(f"{code}: {q.get('price')} (prev {q.get('prev_close')}) {q.get('date')} {q.get('time')}")

    with open(PRICES, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
