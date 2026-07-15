"""Tests for sentiment tools."""
import pytest
from unittest.mock import patch, MagicMock


class TestScoreSentiment:
    @pytest.mark.unit
    def test_empty_headlines_returns_zero(self):
        from tools.sentiment import score_sentiment
        result = score_sentiment([])
        assert result["score"] == 0.0
        assert result["confidence"] == 0.0

    @pytest.mark.unit
    @patch("tools.sentiment._load_finbert")
    def test_positive_headlines_score_positive(self, mock_load):
        mock_pipe = MagicMock()
        mock_pipe.return_value = [
            [{"label": "positive", "score": 0.9}, {"label": "negative", "score": 0.05}, {"label": "neutral", "score": 0.05}],
            [{"label": "positive", "score": 0.8}, {"label": "negative", "score": 0.1}, {"label": "neutral", "score": 0.1}],
        ]
        mock_load.return_value = mock_pipe

        from tools.sentiment import score_sentiment
        result = score_sentiment(["Great earnings!", "Revenue up 20%"])
        assert result["score"] > 0.5

    @pytest.mark.unit
    @patch("tools.sentiment._load_finbert")
    def test_negative_headlines_score_negative(self, mock_load):
        mock_pipe = MagicMock()
        mock_pipe.return_value = [
            [{"label": "negative", "score": 0.85}, {"label": "positive", "score": 0.1}, {"label": "neutral", "score": 0.05}],
        ]
        mock_load.return_value = mock_pipe

        from tools.sentiment import score_sentiment
        result = score_sentiment(["Company faces massive lawsuit"])
        assert result["score"] < 0

    @pytest.mark.unit
    @patch("tools.sentiment._load_finbert")
    def test_neutral_headlines_score_near_zero(self, mock_load):
        mock_pipe = MagicMock()
        mock_pipe.return_value = [
            [{"label": "neutral", "score": 0.8}, {"label": "positive", "score": 0.1}, {"label": "negative", "score": 0.1}],
        ]
        mock_load.return_value = mock_pipe

        from tools.sentiment import score_sentiment
        result = score_sentiment(["Company schedules routine board meeting"])
        assert abs(result["score"]) < 0.1

    @pytest.mark.unit
    @patch("tools.sentiment._load_finbert")
    def test_model_failure_returns_zero(self, mock_load):
        mock_load.return_value = None

        from tools.sentiment import score_sentiment
        result = score_sentiment(["Some headline"])
        assert result["score"] == 0.0
        assert "error" in result

    @pytest.mark.unit
    @patch("tools.sentiment._load_finbert")
    def test_breakdown_counts_labels(self, mock_load):
        mock_pipe = MagicMock()
        mock_pipe.return_value = [
            [{"label": "positive", "score": 0.9}, {"label": "negative", "score": 0.05}, {"label": "neutral", "score": 0.05}],
            [{"label": "negative", "score": 0.7}, {"label": "positive", "score": 0.2}, {"label": "neutral", "score": 0.1}],
            [{"label": "neutral", "score": 0.6}, {"label": "positive", "score": 0.3}, {"label": "negative", "score": 0.1}],
        ]
        mock_load.return_value = mock_pipe

        from tools.sentiment import score_sentiment
        result = score_sentiment(["a", "b", "c"])
        assert result["breakdown"]["positive"] == 1
        assert result["breakdown"]["negative"] == 1
        assert result["breakdown"]["neutral"] == 1
        assert result["num_headlines"] == 3
