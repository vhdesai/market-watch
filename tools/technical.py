"""Technical analysis tools for agents."""
import logging

import numpy as np
import pandas as pd
try:
    import pandas_ta as ta
except ImportError:
    ta = None
try:
    import yfinance as yf
except ImportError:
    yf = None

logger = logging.getLogger(__name__)


def compute_technicals(symbol: str, **kwargs) -> dict:
    """Compute full technical indicator suite."""
    if yf is None:
        return {"error": "yfinance is not installed"}
    try:
        df = yf.Ticker(symbol).history(period="90d", interval="1d")
        if df is None or len(df) < 30:
            return {"error": f"Insufficient data for {symbol}"}

        # RSI
        if ta is None:
            delta = df["Close"].diff()
            gains = delta.clip(lower=0).rolling(14).mean()
            losses = -delta.clip(upper=0).rolling(14).mean()
            rsi = 100 - (100 / (1 + gains / losses.replace(0, np.nan)))
        else:
            rsi = ta.rsi(df["Close"], length=14)
        rsi_val = round(float(rsi.iloc[-1]), 2) if rsi is not None and not rsi.empty else 50.0

        # MACD
        if ta is None:
            macd_line = df["Close"].ewm(span=12, adjust=False).mean() - df["Close"].ewm(span=26, adjust=False).mean()
            macd_hist = round(float((macd_line - macd_line.ewm(span=9, adjust=False).mean()).iloc[-1]), 4)
        else:
            macd = ta.macd(df["Close"])
            macd_hist = round(float(macd.iloc[-1, 2]), 4) if macd is not None and not macd.empty else 0.0

        # Bollinger Bands
        if ta is None:
            mean = df["Close"].rolling(20).mean()
            std = df["Close"].rolling(20).std()
            upper, lower = float((mean + 2 * std).iloc[-1]), float((mean - 2 * std).iloc[-1])
            has_bands = not np.isnan(upper) and not np.isnan(lower)
        else:
            bbands = ta.bbands(df["Close"], length=20)
            has_bands = bbands is not None and not bbands.empty
            if has_bands:
                upper, lower = float(bbands.iloc[-1, 2]), float(bbands.iloc[-1, 0])
        if has_bands:
            current = float(df["Close"].iloc[-1])
            bb_pct = round((current - lower) / (upper - lower), 4) if upper != lower else 0.5
        else:
            bb_pct = 0.5

        # ADX
        if ta is None:
            adx_val = 0.0
        else:
            adx = ta.adx(df["High"], df["Low"], df["Close"])
            adx_val = round(float(adx.iloc[-1, 0]), 2) if adx is not None and not adx.empty else 0.0

        # EMA crossover
        if ta is None:
            ema9 = df["Close"].ewm(span=9, adjust=False).mean()
            ema21 = df["Close"].ewm(span=21, adjust=False).mean()
        else:
            ema9 = ta.ema(df["Close"], length=9)
            ema21 = ta.ema(df["Close"], length=21)
        if ema9 is not None and ema21 is not None and not ema9.empty and not ema21.empty:
            ema_cross = round(float((ema9.iloc[-1] - ema21.iloc[-1]) / df["Close"].iloc[-1] * 100), 4)
        else:
            ema_cross = 0.0

        # Composite score
        signals = []
        signals.append(-1.0 if rsi_val > 70 else (1.0 if rsi_val < 30 else (rsi_val - 50) / 50))
        signals.append(1.0 if macd_hist > 0 else -1.0)
        signals.append((bb_pct - 0.5) * 2)
        signals.append(float(np.clip(ema_cross / 2, -1, 1)))
        score = round(float(np.mean(signals)), 4)

        return {
            "symbol": symbol,
            "rsi": rsi_val,
            "macd_histogram": macd_hist,
            "bollinger_pct": bb_pct,
            "adx": adx_val,
            "ema_cross": ema_cross,
            "composite_score": score,
            "interpretation": "bullish" if score > 0.3 else ("bearish" if score < -0.3 else "neutral"),
        }
    except Exception as e:
        return {"error": str(e)}


def detect_pattern(symbol: str, lookback_days: int = 30, **kwargs) -> dict:
    """Detect basic chart patterns."""
    if yf is None:
        return {"error": "yfinance is not installed"}
    try:
        df = yf.Ticker(symbol).history(period=f"{lookback_days}d")
        if len(df) < 10:
            return {"pattern": "insufficient_data"}

        closes = df["Close"].values
        recent_high = closes[-5:].max()
        recent_low = closes[-5:].min()
        range_pct = (recent_high - recent_low) / recent_low * 100

        hist_high = closes[:-5].max() if len(closes) > 5 else recent_high
        hist_low = closes[:-5].min() if len(closes) > 5 else recent_low

        pattern = "consolidation"
        if closes[-1] > hist_high:
            pattern = "breakout_up"
        elif closes[-1] < hist_low:
            pattern = "breakout_down"
        elif range_pct < 2:
            pattern = "tight_range"

        return {"symbol": symbol, "pattern": pattern, "range_pct": round(float(range_pct), 2)}
    except Exception as e:
        return {"error": str(e)}


def compare_sector(symbol: str, sector: str = "tech", **kwargs) -> dict:
    """Compare stock vs sector ETF."""
    if yf is None:
        return {"error": "yfinance is not installed"}
    sector_etfs = {"tech": "XLK", "auto": "CARZ", "health": "XLV", "finance": "XLF", "energy": "XLE"}
    etf = sector_etfs.get(sector, "SPY")
    try:
        stock = yf.Ticker(symbol).history(period="1mo")
        bench = yf.Ticker(etf).history(period="1mo")
        if stock.empty or bench.empty:
            return {"error": "Data unavailable"}
        stock_ret = (stock["Close"].iloc[-1] / stock["Close"].iloc[0] - 1) * 100
        bench_ret = (bench["Close"].iloc[-1] / bench["Close"].iloc[0] - 1) * 100
        return {
            "symbol": symbol,
            "sector_etf": etf,
            "stock_return_1mo": round(float(stock_ret), 2),
            "sector_return_1mo": round(float(bench_ret), 2),
            "relative_strength": round(float(stock_ret - bench_ret), 2),
        }
    except Exception as e:
        return {"error": str(e)}


def compute_correlation(symbol: str, benchmark: str = "SPY", **kwargs) -> dict:
    """Compute correlation between symbol and benchmark."""
    if yf is None:
        return {"error": "yfinance is not installed"}
    try:
        stock = yf.Ticker(symbol).history(period="3mo")["Close"].pct_change().dropna()
        bench = yf.Ticker(benchmark).history(period="3mo")["Close"].pct_change().dropna()
        min_len = min(len(stock), len(bench))
        corr = round(float(stock.iloc[-min_len:].corr(bench.iloc[-min_len:])), 4)
        return {"symbol": symbol, "benchmark": benchmark, "correlation": corr}
    except Exception as e:
        return {"error": str(e)}
