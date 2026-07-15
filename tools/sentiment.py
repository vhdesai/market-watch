"""Sentiment analysis tools for agents."""
import logging
from typing import Optional

logger = logging.getLogger(__name__)
_pipeline = None


def _load_finbert():
    """Load FinBERT model, trying MPS first then CPU."""
    global _pipeline
    if _pipeline is not None:
        return _pipeline
    try:
        from transformers import pipeline
        _pipeline = pipeline(
            "sentiment-analysis", model="ProsusAI/finbert",
            device="mps", top_k=None
        )
        logger.info("FinBERT loaded on MPS")
    except Exception:
        try:
            from transformers import pipeline
            _pipeline = pipeline(
                "sentiment-analysis", model="ProsusAI/finbert",
                top_k=None
            )
            logger.info("FinBERT loaded on CPU")
        except Exception as e:
            logger.error(f"FinBERT load failed: {e}")
    return _pipeline


def score_sentiment(headlines: list[str], **kwargs) -> dict:
    """Score news headlines for financial sentiment. Returns -1 to +1."""
    if not headlines:
        return {"score": 0.0, "confidence": 0.0, "breakdown": {}}

    pipe = _load_finbert()
    if pipe is None:
        return {"score": 0.0, "confidence": 0.0, "error": "Model unavailable"}

    try:
        results = pipe([h[:512] for h in headlines], batch_size=8)
    except Exception as e:
        return {"score": 0.0, "confidence": 0.0, "error": str(e)}

    scores = []
    breakdown = {"positive": 0, "negative": 0, "neutral": 0}

    for result in results:
        if isinstance(result, list):
            best = max(result, key=lambda x: x["score"])
        else:
            best = result
        label = best["label"].lower()
        conf = best["score"]

        breakdown[label] = breakdown.get(label, 0) + 1
        if label == "positive":
            scores.append(conf)
        elif label == "negative":
            scores.append(-conf)
        else:
            scores.append(0.0)

    avg = sum(scores) / len(scores)
    return {
        "score": round(avg, 4),
        "confidence": round(sum(abs(s) for s in scores) / len(scores), 4),
        "breakdown": breakdown,
        "num_headlines": len(headlines),
    }
