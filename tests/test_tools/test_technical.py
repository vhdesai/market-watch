"""Tests for technical analysis tools."""
import pytest
import pandas as pd
import numpy as np
from unittest.mock import patch, MagicMock


class TestComputeTechnicals:
    @pytest.mark.unit
    @patch("tools.technical.yf")
    def test_returns_all_indicators(self, mock_yf):
        """Should compute RSI, MACD, Bollinger, ADX, EMA cross."""
        np.random.seed(42)
        dates = pd.date_range("2024-01-01", periods=90)
        prices = 150 + np.cumsum(np.random.randn(90) * 2)
        df = pd.DataFrame({
            "Open": prices - 1,
            "High": prices + 2,
            "Low": prices - 2,
            "Close": prices,
            "Volume": np.random.randint(30000000, 60000000, 90),
        }, index=dates)

        mock_ticker = MagicMock()
        mock_ticker.history.return_value = df
        mock_yf.Ticker.return_value = mock_ticker

        from tools.technical import compute_technicals
        result = compute_technicals("AAPL")

        assert "rsi" in result
        assert "macd_histogram" in result
        assert "bollinger_pct" in result
        assert "adx" in result
        assert "composite_score" in result
        assert -1 <= result["composite_score"] <= 1
        assert result["interpretation"] in ("bullish", "bearish", "neutral")

    @pytest.mark.unit
    @patch("tools.technical.yf")
    def test_handles_insufficient_data(self, mock_yf):
        df = pd.DataFrame({
            "Open": [1, 2], "High": [2, 3], "Low": [0, 1],
            "Close": [1.5, 2.5], "Volume": [100, 200],
        }, index=pd.date_range("2024-01-01", periods=2))

        mock_ticker = MagicMock()
        mock_ticker.history.return_value = df
        mock_yf.Ticker.return_value = mock_ticker

        from tools.technical import compute_technicals
        result = compute_technicals("FAKE")
        assert "error" in result


class TestDetectPattern:
    @pytest.mark.unit
    @patch("tools.technical.yf")
    def test_detects_breakout(self, mock_yf):
        dates = pd.date_range("2024-01-01", periods=30)
        prices = list(range(100, 125)) + [130, 132, 135, 138, 140]
        df = pd.DataFrame({
            "Open": prices, "High": [p + 2 for p in prices],
            "Low": [p - 1 for p in prices], "Close": prices,
            "Volume": [1000000] * 30,
        }, index=dates)

        mock_ticker = MagicMock()
        mock_ticker.history.return_value = df
        mock_yf.Ticker.return_value = mock_ticker

        from tools.technical import detect_pattern
        result = detect_pattern("TEST", lookback_days=30)
        assert result["pattern"] == "breakout_up"

    @pytest.mark.unit
    @patch("tools.technical.yf")
    def test_detects_insufficient_data(self, mock_yf):
        df = pd.DataFrame({
            "Open": [1, 2], "High": [2, 3], "Low": [0, 1],
            "Close": [1.5, 2.5], "Volume": [100, 200],
        }, index=pd.date_range("2024-01-01", periods=2))

        mock_ticker = MagicMock()
        mock_ticker.history.return_value = df
        mock_yf.Ticker.return_value = mock_ticker

        from tools.technical import detect_pattern
        result = detect_pattern("TINY", lookback_days=2)
        assert result["pattern"] == "insufficient_data"


class TestCompareSector:
    @pytest.mark.unit
    @patch("tools.technical.yf")
    def test_returns_relative_strength(self, mock_yf):
        stock_data = pd.DataFrame({"Close": [100, 110]}, index=pd.date_range("2024-01-01", periods=2))
        etf_data = pd.DataFrame({"Close": [200, 205]}, index=pd.date_range("2024-01-01", periods=2))

        def ticker_side_effect(symbol):
            mock = MagicMock()
            if symbol == "AAPL":
                mock.history.return_value = stock_data
            else:
                mock.history.return_value = etf_data
            return mock

        mock_yf.Ticker.side_effect = ticker_side_effect

        from tools.technical import compare_sector
        result = compare_sector("AAPL", sector="tech")
        assert "relative_strength" in result
        assert result["stock_return_1mo"] > result["sector_return_1mo"]
