"""
API Cost & Token Tracker — logs every LLM/embedding call for frontend display.

Usage:
    tracker = CostTracker()
    tracker.log_llm("gemini-3.5-flash-lite", 1000, 500, 0.3)
    tracker.log_embedding("text-embedding-3-large", 200, 3072)
    summary = tracker.summary()
"""
import time
import logging
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

# Pricing (USD per 1M tokens) — approximate
PRICING = {
    "gemini-3.1-flash-lite": {"input": 0.015, "output": 0.06},
    "gemini-3.5-flash-lite": {"input": 0.015, "output": 0.06},
    "gemini-2.5-flash-lite": {"input": 0.015, "output": 0.06},
    "gemini-2.5-flash": {"input": 0.05, "output": 0.2},
    "gemini-3.5-flash": {"input": 0.05, "output": 0.2},
    "gemini-3.6-flash": {"input": 0.05, "output": 0.2},
    "gemini-3.7-flash": {"input": 0.08, "output": 0.3},
    "gemini-3.8-flash": {"input": 0.1, "output": 0.4},
    "gemini-2.5-pro": {"input": 0.3, "output": 1.2},
    "text-embedding-3-large": {"input": 0.13, "output": 0},
    "gemini-embedding-001": {"input": 0.15, "output": 0},  # Paid tier approx; free tier = $0
}


@dataclass
class APICall:
    timestamp: float
    service: str  # "llm" | "embedding" | "ocr"
    model: str
    tokens_in: int = 0
    tokens_out: int = 0
    dimensions: int = 0
    duration_ms: int = 0
    cost_usd: float = 0
    node: str = ""  # which pipeline node
    detail: str = ""


@dataclass
class CostTracker:
    calls: list[APICall] = field(default_factory=list)
    start_time: float = field(default_factory=time.time)

    def log_llm(self, model: str, tokens_in: int, tokens_out: int, duration_s: float, node: str = "", detail: str = "") -> APICall:
        pricing = PRICING.get(model, {"input": 0.1, "output": 0.4})
        cost = (tokens_in * pricing["input"] + tokens_out * pricing["output"]) / 1_000_000

        call = APICall(
            timestamp=time.time(),
            service="llm",
            model=model,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            duration_ms=int(duration_s * 1000),
            cost_usd=round(cost, 6),
            node=node,
            detail=detail,
        )
        self.calls.append(call)
        logger.info(f"[COST] LLM {model}: {tokens_in}in/{tokens_out}out, {duration_s:.1f}s, ${cost:.6f} [{node}]")
        return call

    def log_embedding(self, model: str, num_tokens: int, dimensions: int, num_texts: int = 1, duration_s: float = 0, node: str = "") -> APICall:
        pricing = PRICING.get(model, {"input": 0.13, "output": 0})
        cost = num_tokens * pricing["input"] / 1_000_000

        call = APICall(
            timestamp=time.time(),
            service="embedding",
            model=model,
            tokens_in=num_tokens,
            dimensions=dimensions,
            duration_ms=int(duration_s * 1000),
            cost_usd=round(cost, 6),
            node=node,
            detail=f"{num_texts} texts",
        )
        self.calls.append(call)
        logger.info(f"[COST] Embed {model}: {num_tokens}tok, {num_texts}texts, dim={dimensions}, ${cost:.6f} [{node}]")
        return call

    def log_ocr(self, service: str, num_pages: int, duration_s: float, node: str = "") -> APICall:
        call = APICall(
            timestamp=time.time(),
            service="ocr",
            model=service,
            duration_ms=int(duration_s * 1000),
            node=node,
            detail=f"{num_pages} pages",
        )
        self.calls.append(call)
        logger.info(f"[COST] OCR {service}: {num_pages} pages, {duration_s:.1f}s [{node}]")
        return call

    def summary(self) -> dict:
        total_tokens_in = sum(c.tokens_in for c in self.calls)
        total_tokens_out = sum(c.tokens_out for c in self.calls)
        total_cost = sum(c.cost_usd for c in self.calls)
        total_duration = sum(c.duration_ms for c in self.calls)
        elapsed = time.time() - self.start_time

        return {
            "total_calls": len(self.calls),
            "total_tokens_in": total_tokens_in,
            "total_tokens_out": total_tokens_out,
            "total_tokens": total_tokens_in + total_tokens_out,
            "total_cost_usd": round(total_cost, 6),
            "total_duration_ms": total_duration,
            "elapsed_s": round(elapsed, 1),
            "calls": [
                {
                    "service": c.service,
                    "model": c.model,
                    "tokens_in": c.tokens_in,
                    "tokens_out": c.tokens_out,
                    "cost_usd": c.cost_usd,
                    "duration_ms": c.duration_ms,
                    "node": c.node,
                    "detail": c.detail,
                }
                for c in self.calls
            ],
            "by_model": self._group_by_model(),
        }

    def _group_by_model(self) -> dict:
        groups: dict[str, dict] = {}
        for c in self.calls:
            if c.model not in groups:
                groups[c.model] = {"calls": 0, "tokens_in": 0, "tokens_out": 0, "cost_usd": 0}
            g = groups[c.model]
            g["calls"] += 1
            g["tokens_in"] += c.tokens_in
            g["tokens_out"] += c.tokens_out
            g["cost_usd"] = round(g["cost_usd"] + c.cost_usd, 6)
        return groups


# Global tracker instance (reset per pipeline run)
_current_tracker: CostTracker | None = None


def get_tracker() -> CostTracker:
    global _current_tracker
    if _current_tracker is None:
        _current_tracker = CostTracker()
    return _current_tracker


def reset_tracker() -> CostTracker:
    global _current_tracker
    _current_tracker = CostTracker()
    return _current_tracker
