#!/usr/bin/env python3
"""
stock_data.py — Fetch stock price data and news for a given ticker.
Uses only Python stdlib (urllib, json). No pip installs needed.
Outputs structured text for Claude to analyze.
"""

import json
import sys
import urllib.request
import urllib.error
import urllib.parse
from datetime import datetime, timedelta, timezone, time as dtime

# US Eastern timezone (UTC-5 / UTC-4 during DST)
def _get_et_now():
    """Return current datetime in US Eastern (approximate DST handling)."""
    utc_now = datetime.now(timezone.utc)
    # Rough DST: Mar second Sun – Nov first Sun. Good enough for market hours.
    year = utc_now.year
    mar1 = datetime(year, 3, 1, tzinfo=timezone.utc)
    nov1 = datetime(year, 11, 1, tzinfo=timezone.utc)
    mar_second_sun = mar1 + timedelta(days=(6 - mar1.weekday()) % 7 + 7)
    nov_first_sun = nov1 + timedelta(days=(6 - nov1.weekday()) % 7)
    if mar_second_sun <= utc_now < nov_first_sun:
        et_offset = timezone(timedelta(hours=-4))  # EDT
    else:
        et_offset = timezone(timedelta(hours=-5))  # EST
    return utc_now.astimezone(et_offset)


def is_market_open():
    """Check if US stock market is currently in regular trading hours."""
    now_et = _get_et_now()
    if now_et.weekday() >= 5:  # Saturday=5, Sunday=6
        return False
    market_open = dtime(9, 30)
    market_close = dtime(16, 0)
    return market_open <= now_et.time() <= market_close


def fetch_json(url, headers=None):
    """Fetch JSON from a URL. Returns parsed dict or None on failure."""
    req = urllib.request.Request(url)
    req.add_header("User-Agent", "Mozilla/5.0 (stock-mover-plugin/1.0)")
    if headers:
        for k, v in headers.items():
            req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode())
    except Exception as e:
        print(f"[FETCH ERROR] {url}: {e}", file=sys.stderr)
        return None


def fetch_yahoo_quote(ticker):
    """Fetch quote summary from Yahoo Finance v8 chart API."""
    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(ticker)}"
        f"?range=5d&interval=1d&includePrePost=false"
    )
    data = fetch_json(url)
    if not data:
        return None
    try:
        result = data["chart"]["result"][0]
        meta = result["meta"]
        indicators = result["indicators"]["quote"][0]
        timestamps = result.get("timestamp", [])

        rows = []
        for i, ts in enumerate(timestamps):
            rows.append({
                "date": datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d"),
                "open": _safe_round(indicators["open"][i]),
                "high": _safe_round(indicators["high"][i]),
                "low": _safe_round(indicators["low"][i]),
                "close": _safe_round(indicators["close"][i]),
                "volume": indicators["volume"][i],
            })

        return {
            "ticker": meta.get("symbol", ticker.upper()),
            "name": meta.get("longName") or meta.get("shortName"),
            "currency": meta.get("currency", "USD"),
            "exchange": meta.get("fullExchangeName") or meta.get("exchangeName", "N/A"),
            "current_price": _safe_round(meta.get("regularMarketPrice")),
            "previous_close": _safe_round(meta.get("chartPreviousClose") or meta.get("previousClose")),
            "52w_high": _safe_round(meta.get("fiftyTwoWeekHigh")),
            "52w_low": _safe_round(meta.get("fiftyTwoWeekLow")),
            "day_high": _safe_round(meta.get("regularMarketDayHigh")),
            "day_low": _safe_round(meta.get("regularMarketDayLow")),
            "daily_bars": rows,
        }
    except (KeyError, IndexError, TypeError) as e:
        print(f"[PARSE ERROR] Yahoo chart: {e}", file=sys.stderr)
        return None


def fetch_intraday(ticker):
    """Fetch intraday 5-min data for today (or last trading day)."""
    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(ticker)}"
        f"?range=1d&interval=5m&includePrePost=false"
    )
    data = fetch_json(url)
    if not data:
        return None
    try:
        result = data["chart"]["result"][0]
        indicators = result["indicators"]["quote"][0]
        timestamps = result.get("timestamp", [])
        if not timestamps:
            return None

        open_price = None
        close_price = None
        high_price = float("-inf")
        low_price = float("inf")
        for i in range(len(timestamps)):
            c = indicators["close"][i]
            o = indicators["open"][i]
            h = indicators["high"][i]
            lo = indicators["low"][i]
            if c is None:
                continue
            if open_price is None and o is not None:
                open_price = o
            close_price = c
            if h is not None and h > high_price:
                high_price = h
            if lo is not None and lo < low_price:
                low_price = lo

        return {
            "intraday_open": _safe_round(open_price),
            "intraday_latest": _safe_round(close_price),
            "intraday_high": _safe_round(high_price if high_price != float("-inf") else None),
            "intraday_low": _safe_round(low_price if low_price != float("inf") else None),
            "data_points": len([t for t in timestamps if indicators["close"][timestamps.index(t)] is not None]),
            "date": datetime.fromtimestamp(timestamps[0], tz=timezone.utc).strftime("%Y-%m-%d"),
        }
    except (KeyError, IndexError, TypeError):
        return None


def _safe_round(v, n=2):
    if v is None:
        return None
    try:
        return round(float(v), n)
    except (ValueError, TypeError):
        return v


def compute_move(quote):
    """Compute % change and direction."""
    if not quote or not quote.get("daily_bars"):
        return {}
    bars = quote["daily_bars"]
    current = quote.get("current_price")
    prev_close = quote.get("previous_close")

    if current and prev_close and prev_close != 0:
        change = current - prev_close
        pct = (change / prev_close) * 100
        return {
            "price_change": round(change, 2),
            "pct_change": round(pct, 2),
            "direction": "UP" if change > 0 else ("DOWN" if change < 0 else "FLAT"),
        }

    if len(bars) >= 2:
        last = bars[-1]["close"]
        prev = bars[-2]["close"]
        if last and prev and prev != 0:
            change = last - prev
            pct = (change / prev) * 100
            return {
                "price_change": round(change, 2),
                "pct_change": round(pct, 2),
                "direction": "UP" if change > 0 else ("DOWN" if change < 0 else "FLAT"),
            }
    return {}


def main():
    if len(sys.argv) < 2:
        print("ERROR: No ticker provided. Usage: stock_data.py TICKER", file=sys.stderr)
        sys.exit(1)

    ticker = sys.argv[1].strip().upper()
    market_open = is_market_open()
    now_et = _get_et_now()

    print(f"=== STOCK DATA FOR {ticker} ===")
    print(f"Timestamp (ET): {now_et.strftime('%Y-%m-%d %H:%M:%S %Z')}")
    print(f"Market Status: {'OPEN — using live data' if market_open else 'CLOSED — using last trading day data'}")
    print()

    # Fetch quote
    quote = fetch_yahoo_quote(ticker)
    if not quote:
        print(f"ERROR: Could not fetch data for ticker '{ticker}'. Verify it's a valid symbol.")
        sys.exit(1)

    move = compute_move(quote)
    intraday = fetch_intraday(ticker) if market_open else None

    # Output structured data
    print(f"--- QUOTE ---")
    print(f"Ticker: {quote['ticker']}")
    if quote.get("name"):
        print(f"Name: {quote['name']}")
    print(f"Exchange: {quote['exchange']}")
    print(f"Currency: {quote['currency']}")
    print(f"Current Price: {quote['current_price']}")
    print(f"Previous Close: {quote['previous_close']}")
    if quote.get("52w_high"):
        print(f"52-Week High: {quote['52w_high']}")
    if quote.get("52w_low"):
        print(f"52-Week Low: {quote['52w_low']}")
    if quote.get("day_high"):
        print(f"Day High: {quote['day_high']}")
    if quote.get("day_low"):
        print(f"Day Low: {quote['day_low']}")
    print()

    if move:
        print(f"--- MOVE ---")
        print(f"Direction: {move.get('direction', 'N/A')}")
        print(f"Price Change: {move.get('price_change', 'N/A')}")
        print(f"% Change: {move.get('pct_change', 'N/A')}%")
        print()

    if intraday:
        print(f"--- INTRADAY ({intraday['date']}) ---")
        print(f"Open: {intraday['intraday_open']}")
        print(f"Latest: {intraday['intraday_latest']}")
        print(f"High: {intraday['intraday_high']}")
        print(f"Low: {intraday['intraday_low']}")
        print(f"Data Points: {intraday['data_points']}")
        print()

    print(f"--- DAILY BARS (last 5 trading days) ---")
    for bar in quote["daily_bars"]:
        vol_str = f"{bar['volume']:,}" if bar['volume'] else "N/A"
        print(f"  {bar['date']}: O={bar['open']} H={bar['high']} L={bar['low']} C={bar['close']} V={vol_str}")

    # Volume anomaly
    if len(quote["daily_bars"]) >= 3:
        vols = [b["volume"] for b in quote["daily_bars"] if b["volume"]]
        if len(vols) >= 2:
            avg_vol = sum(vols[:-1]) / len(vols[:-1])
            last_vol = vols[-1]
            if avg_vol > 0:
                vol_ratio = last_vol / avg_vol
                print(f"\n--- VOLUME ANALYSIS ---")
                print(f"Latest Day Volume: {last_vol:,}")
                print(f"Prior Days Avg Volume: {int(avg_vol):,}")
                print(f"Volume Ratio: {round(vol_ratio, 2)}x")
                if vol_ratio > 1.5:
                    print(f"⚠ ELEVATED volume ({round(vol_ratio, 1)}x average) — suggests significant catalyst")
                elif vol_ratio < 0.5:
                    print(f"Low volume ({round(vol_ratio, 1)}x average) — move may lack conviction")

    print("\n=== END DATA ===")


if __name__ == "__main__":
    main()
