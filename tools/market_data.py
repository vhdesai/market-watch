"""Market data tools for agents."""
import time
import logging
from typing import Optional

import pandas as pd
try:
    import yfinance as yf
except ImportError:
    yf = None

logger = logging.getLogger(__name__)

_cache: dict[str, tuple[float, any]] = {}
CACHE_TTL = 300


def _cached(key: str, func, ttl=CACHE_TTL):
    now = time.time()
    if key in _cache and now - _cache[key][0] < ttl:
        return _cache[key][1]
    result = func()
    _cache[key] = (now, result)
    return result


def fetch_prices(symbol: str, period: str = "3mo", interval: str = "1d", **kwargs) -> dict:
    """Fetch OHLCV price data. Returns summary dict."""
    if yf is None:
        return {"error": "yfinance is not installed"}
    def _fetch():
        try:
            df = yf.Ticker(symbol).history(period=period, interval=interval)
            if df.empty:
                return {"error": f"No data for {symbol}"}
            latest = df.iloc[-1]
            prev = df.iloc[-2] if len(df) > 1 else latest
            change_pct = (latest["Close"] - prev["Close"]) / prev["Close"] * 100
            avg_volume = df["Volume"].mean()
            return {
                "symbol": symbol,
                "price": round(float(latest["Close"]), 2),
                "change_pct": round(float(change_pct), 2),
                "volume": int(latest["Volume"]),
                "avg_volume": int(avg_volume),
                "volume_ratio": round(float(latest["Volume"] / avg_volume), 2) if avg_volume > 0 else 1.0,
                "high_52w": round(float(df["Close"].max()), 2),
                "low_52w": round(float(df["Close"].min()), 2),
                "data_points": len(df),
            }
        except Exception as e:
            return {"error": str(e)}

    return _cached(f"prices_{symbol}_{period}_{interval}", _fetch)


def fetch_news(symbol: str, max_items: int = 5, **kwargs) -> list[dict]:
    """Fetch recent news for a symbol."""
    if yf is None:
        return []
    def _fetch():
        try:
            ticker = yf.Ticker(symbol)
            news = ticker.news[:max_items] if ticker.news else []
            return [
                {
                    "title": n.get("title", ""),
                    "publisher": n.get("publisher", ""),
                    "published": n.get("providerPublishTime", 0),
                }
                for n in news
            ]
        except Exception as e:
            logger.error(f"News fetch failed: {e}")
            return []

    return _cached(f"news_{symbol}", _fetch)


def get_market_summary(**kwargs) -> dict:
    """Get broad market context."""
    if yf is None:
        return {"error": "yfinance is not installed", "market_sentiment": "unknown"}
    def _fetch():
        try:
            spy = yf.Ticker("SPY").history(period="2d")
            vix = yf.Ticker("^VIX").history(period="1d")
            spy_change = 0.0
            if len(spy) > 1:
                spy_change = (spy["Close"].iloc[-1] - spy["Close"].iloc[-2]) / spy["Close"].iloc[-2] * 100
            vix_val = float(vix["Close"].iloc[-1]) if not vix.empty else 20.0
            return {
                "spy_change_pct": round(float(spy_change), 2),
                "vix": round(vix_val, 2),
                "market_sentiment": "bullish" if spy_change > 0.5 else ("bearish" if spy_change < -0.5 else "neutral"),
            }
        except Exception as e:
            return {"error": str(e), "market_sentiment": "unknown"}

    return _cached("market_summary", _fetch)


def check_earnings(symbol: str, **kwargs) -> dict:
    """Check upcoming earnings date."""
    if yf is None:
        return {"symbol": symbol, "has_upcoming": False, "error": "yfinance is not installed"}
    try:
        ticker = yf.Ticker(symbol)
        cal = ticker.calendar
        if cal is not None and not (hasattr(cal, 'empty') and cal.empty):
            return {"symbol": symbol, "has_upcoming": True, "calendar": str(cal)}
        return {"symbol": symbol, "has_upcoming": False}
    except Exception:
        return {"symbol": symbol, "has_upcoming": False}
