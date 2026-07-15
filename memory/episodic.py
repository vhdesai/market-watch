"""Episodic memory — stores trade decisions, outcomes, and reflections."""
import logging
import time
import uuid
from sqlalchemy import create_engine, Column, String, Float, Integer, Text
from sqlalchemy.orm import declarative_base, sessionmaker

logger = logging.getLogger(__name__)
Base = declarative_base()


class TradeRecord(Base):
    __tablename__ = "trades"

    id = Column(String, primary_key=True)
    symbol = Column(String, nullable=False, index=True)
    action = Column(String, nullable=False)
    score = Column(Float)
    confidence = Column(Float)
    reasoning = Column(Text)
    technical_score = Column(Float)
    sentiment_score = Column(Float)
    momentum_score = Column(Float)
    timestamp = Column(Float, default=time.time)
    # Outcome tracking
    outcome = Column(String, default="pending")
    pnl_pct = Column(Float, default=0.0)
    outcome_timestamp = Column(Float, nullable=True)
    # Reflection
    reflection = Column(Text, nullable=True)
    lesson_learned = Column(Text, nullable=True)


class StrategyAdjustment(Base):
    __tablename__ = "strategy_adjustments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    parameter = Column(String, nullable=False)
    old_value = Column(Float)
    new_value = Column(Float)
    reason = Column(Text)
    timestamp = Column(Float, default=time.time)
    performance_before = Column(Float)
    performance_after = Column(Float, nullable=True)


class EpisodicMemory:
    """Manages trade history, outcomes, and strategy evolution."""

    def __init__(self, db_path: str = "data/stock_alerts.db"):
        if db_path == ":memory:":
            self.engine = create_engine("sqlite:///:memory:", echo=False)
        else:
            self.engine = create_engine(f"sqlite:///{db_path}", echo=False)
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine)

    def store_trade(self, trade_data: dict) -> str:
        """Store a new trade decision."""
        session = self.Session()
        trade_id = str(uuid.uuid4())
        try:
            record = TradeRecord(id=trade_id, **trade_data)
            session.add(record)
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
        logger.info(f"Stored trade: {trade_id}")
        return trade_id

    def record_outcome(self, trade_id: str, outcome: str, pnl_pct: float):
        """Record the outcome of a past trade."""
        session = self.Session()
        trade = session.query(TradeRecord).filter_by(id=trade_id).first()
        if trade:
            trade.outcome = outcome
            trade.pnl_pct = pnl_pct
            trade.outcome_timestamp = time.time()
            session.commit()
        session.close()

    def store_reflection(self, trade_id: str, outcome: str, pnl_pct: float) -> str:
        """Store a post-trade reflection."""
        session = self.Session()
        trade = session.query(TradeRecord).filter_by(id=trade_id).first()
        if trade:
            trade.reflection = f"Outcome: {outcome}, PnL: {pnl_pct:+.1%}"
            trade.outcome = "win" if pnl_pct > 0 else ("loss" if pnl_pct < 0 else "breakeven")
            trade.pnl_pct = pnl_pct
            session.commit()
            result = f"Reflected on {trade_id}: {outcome}"
        else:
            result = f"Trade {trade_id} not found"
        session.close()
        return result

    def get_similar_trades(self, symbol: str, action: str, limit: int = 5) -> list[dict]:
        """Recall past trades for this symbol with outcomes."""
        session = self.Session()
        trades = (
            session.query(TradeRecord)
            .filter_by(symbol=symbol, action=action)
            .filter(TradeRecord.outcome != "pending")
            .order_by(TradeRecord.timestamp.desc())
            .limit(limit)
            .all()
        )
        results = [
            {
                "id": t.id,
                "score": t.score,
                "outcome": t.outcome,
                "pnl_pct": t.pnl_pct,
                "reasoning": t.reasoning[:200] if t.reasoning else "",
                "reflection": t.reflection,
            }
            for t in trades
        ]
        session.close()
        return results

    def get_performance_summary(self) -> dict:
        """Get overall trading performance metrics."""
        session = self.Session()
        trades = session.query(TradeRecord).filter(TradeRecord.outcome != "pending").all()

        if not trades:
            session.close()
            return {"total_trades": 0, "win_rate": 0.0, "avg_pnl": 0.0}

        wins = sum(1 for t in trades if t.outcome == "win")
        total_pnl = sum(t.pnl_pct for t in trades)

        summary = {
            "total_trades": len(trades),
            "win_rate": wins / len(trades) if trades else 0,
            "avg_pnl": total_pnl / len(trades) if trades else 0,
            "total_pnl": total_pnl,
            "best_trade": max((t.pnl_pct for t in trades), default=0),
            "worst_trade": min((t.pnl_pct for t in trades), default=0),
        }
        session.close()
        return summary

    def recall(self, query: str, top_k: int = 5) -> list[dict]:
        """Simple keyword-based recall."""
        session = self.Session()
        trades = (
            session.query(TradeRecord)
            .filter(
                TradeRecord.reasoning.contains(query)
                | TradeRecord.symbol.contains(query)
            )
            .order_by(TradeRecord.timestamp.desc())
            .limit(top_k)
            .all()
        )
        results = [
            {
                "id": t.id,
                "symbol": t.symbol,
                "action": t.action,
                "outcome": t.outcome,
                "reasoning": t.reasoning[:200] if t.reasoning else "",
            }
            for t in trades
        ]
        session.close()
        return results
