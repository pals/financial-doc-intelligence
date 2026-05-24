from dataclasses import dataclass

# USD per 1 million tokens
_PRICING: dict[str, dict[str, float]] = {
    "llama-3.1-8b-instant": {"input": 0.0, "output": 0.0},
    "all-MiniLM-L6-v2": {"input": 0.0, "output": 0.0},
}


@dataclass
class LLMCallLog:
    model: str
    operation: str
    prompt_tokens: int
    completion_tokens: int
    latency_ms: float
    cost_usd: float

    def __str__(self) -> str:
        return (
            f"[{self.operation}] {self.model} | "
            f"in={self.prompt_tokens} out={self.completion_tokens} | "
            f"{self.latency_ms:.0f}ms | ${self.cost_usd:.6f}"
        )


def compute_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    pricing = _PRICING.get(model, {"input": 0.0, "output": 0.0})
    return (
        prompt_tokens * pricing["input"] + completion_tokens * pricing["output"]
    ) / 1_000_000


def make_log(
    model: str,
    operation: str,
    prompt_tokens: int,
    completion_tokens: int,
    latency_ms: float,
) -> LLMCallLog:
    return LLMCallLog(
        model=model,
        operation=operation,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        latency_ms=latency_ms,
        cost_usd=compute_cost(model, prompt_tokens, completion_tokens),
    )
