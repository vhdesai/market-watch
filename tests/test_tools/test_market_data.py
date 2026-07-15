"""Tests for market data tools."""
import pytest
from unittest.mock import patch, MagicMock
import pandas as pd
import numpy as np


class TestFetchPrices:
    @pytest.mark.unit
    @patch("tools.market_data.yf")
    def test_returns_price_dict(self, mock_yf):
        """Should return structured price data."""
        dates = pd.date_range("2024-01-01", periods=5)
        df = pd.DataFrame({
            "Open": [180, 181, 182, 183, 184],
            "High": [185, 186, 187, 188, 189],
            "Low": [178, 179, 180, 181, 182],
            "Close": [182, 183, 184, 185, 186],
            "Volume": [50e6, 45e6, 55e6, 48e6, 52e6],
        }, index=dates)

        mock_ticker = MagicMock()
        mock_ticker.history.return_value = df
        mock_yf.Ticker.return_value = mock_ticker

        from tools.market_data import fetch_prices, _cache
        _cache.clear()

        result = fetch_prices("AAPL", period="5d")
        assert result["symbol"] == "AAPL"
        assert result["price"] == 186.0
        assert "change_pct" in result
        assert "volume_ratio" in result
        assert result["data_points"] == 5

    @pytest.mark.unit
    @patch("tools.market_data.yf")
    def test_handles_empty_data(self, mock_yf):
        mock_ticker = MagicMock()
        mock_ticker.history.return_value = pd.DataFrame()
        mock_yf.Ticker.return_value = mock_ticker

        from tools.market_data import fetch_prices, _cache
        _cache.clear()

        result = fetch_prices("FAKE")
        assert "error" in result

    @pytest.mark.unit
    @patch("tools.market_data.yf")
    def test_caching_works(self, mock_yf):
        """Second call should use cache."""
        dates = pd.date_range("2024-01-01", periods=3)
        df = pd.DataFrame({
            "Open": [1, 2, 3], "High": [2, 3, 4],
            "Low": [0, 1, 2], "Close": [1.5, 2.5, 3.5],
            "Volume": [100, 200, 300],
        }, index=dates)

        mock_ticker = MagicMock()
        mock_ticker.history.return_value = df
        mock_yf.Ticker.return_value = mock_ticker

        from tools.market_data import fetch_prices, _cache
        _cache.clear()

        result1 = fetch_prices("CACHE_TEST", period="3d")
        result2 = fetch_prices("CACHE_TEST", period="3d")

        # Should only call history once due to cache
        assert mock_ticker.history.call_count == 1
        assert result1 == result2


class TestFetchNews:
    @pytest.mark.unit
    @patch("tools.market_data.yf")
    def test_returns_news_list(self, mock_yf):
        mock_ticker = MagicMock()
        mock_ticker.news = [
            {"title": "Test headline", "publisher": "Reuters", "providerPublishTime": 1700000000},
        ]
        mock_yf.Ticker.return_value = mock_ticker

        from tools.market_data import fetch_news, _cache
        _cache.clear()

        result = fetch_news("AAPL", max_items=5)
        assert len(result) == 1
        assert result[0]["title"] == "Test headline"

    @pytest.mark.unit
    @patch("tools.market_data.yf")
    def test_handles_no_news(self, mock_yf):
        mock_ticker = MagicMock()
        mock_ticker.news = None
        mock_yf.Ticker.return_value = mock_ticker

        from tools.market_data import fetch_news, _cache
        _cache.clear()

        result = fetch_news("NONEWS")
        assert result == []


class TestMarketSummary:
    @pytest.mark.unit
    @patch("tools.market_data.yf")
    def test_returns_market_context(self, mock_yf):
        spy_data = pd.DataFrame({"Close": [450, 455]}, index=pd.date_range("2024-01-01", periods=2))
        vix_data = pd.DataFrame({"Close": [16.5]}, index=pd.date_range("2024-01-01", periods=1))

        def ticker_side_effect(symbol):
            mock = MagicMock()
            if symbol == "SPY":
                mock.history.return_value = spy_data
            elif symbol == "^VIX":
                mock.history.return_value = vix_data
            return mock

        mock_yf.Ticker.side_effect = ticker_side_effect

        from tools.market_data import get_market_summary, _cache
        _cache.clear()

        result = get_market_summary()
        assert "spy_change_pct" in result
        assert "vix" in result
        assert result["market_sentiment"] in ("bullish", "bearish", "neutral")
