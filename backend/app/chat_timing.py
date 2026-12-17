import logging
from contextlib import contextmanager
from dataclasses import dataclass, field
from time import perf_counter
from typing import Literal
from uuid import uuid4

logger = logging.getLogger("uvicorn.error.minime")


@dataclass
class ChatTiming:
    request_id: str = field(default_factory=lambda: uuid4().hex)
    degraded: bool = False
    failures: list[str] = field(default_factory=list)
    started: float = field(default_factory=perf_counter)
    context_ms: float = 0
    embed_ms: float = 0
    qdrant_ms: float = 0
    ttft_ms: float | None = None
    provider: Literal["groq", "groq_backup", "gemini"] | None = None
    llm_ttft_ms: float | None = None
    _llm_started: float | None = field(default=None, init=False)

    def start_provider(self, provider: Literal["groq", "groq_backup", "gemini"]):
        self.provider = provider
        self._llm_started = perf_counter()
        self.llm_ttft_ms = None

    def first_provider_token(self):
        if self._llm_started is not None:
            self.llm_ttft_ms = (perf_counter() - self._llm_started) * 1000

    @contextmanager
    def phase(self, metric: Literal["context_ms", "embed_ms", "qdrant_ms"]):
        started = perf_counter()
        try:
            yield
        finally:
            elapsed = (perf_counter() - started) * 1000
            setattr(self, metric, getattr(self, metric) + elapsed)

    def record_failure(self, phase: str, reason: str):
        self.failures.append(f"{phase}:{reason}")

    def first_token(self):
        self.ttft_ms = (perf_counter() - self.started) * 1000

    def log(self, outcome: Literal["complete", "failed", "cancelled"]):
        total = (perf_counter() - self.started) * 1000
        logger.info(
            "minime_chat outcome=%s context_ms=%.2f embed_ms=%.2f qdrant_ms=%.2f ttft_ms=%s total_ms=%.2f provider=%s llm_ttft_ms=%s request_id=%s failures=%s",
            outcome, self.context_ms, self.embed_ms, self.qdrant_ms,
            "null" if self.ttft_ms is None else f"{self.ttft_ms:.2f}", total,
            self.provider or "null",
            "null" if self.llm_ttft_ms is None else f"{self.llm_ttft_ms:.2f}",
            self.request_id, ",".join(self.failures) or "none",
        )
