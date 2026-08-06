"""Cross-cutting operational concerns: structured logging, correlation
IDs, and per-org quota tracking.

Nothing in this module ever logs raw client notes, assessment content, or
model output -- only counts, durations, IDs, and status codes. Callers are
responsible for never passing sensitive text into `log_event`'s `extra`.
"""
from __future__ import annotations

import json
import logging
import sys
import threading
import time
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional


def new_correlation_id() -> str:
    return f"cor_{uuid.uuid4().hex}"


def new_idempotency_key() -> str:
    return f"idem_{uuid.uuid4().hex}"


class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "time": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
        }
        for key in ("correlation_id", "org_id", "job_id", "report_id", "evidence_id", "event"):
            value = getattr(record, key, None)
            if value is not None:
                payload[key] = value
        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def get_logger(name: str = "cynify_engine") -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(_JsonFormatter())
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
    return logger


def log_event(
    logger: logging.Logger,
    level: int,
    event: str,
    *,
    correlation_id: Optional[str] = None,
    org_id: Optional[str] = None,
    job_id: Optional[str] = None,
    report_id: Optional[str] = None,
    evidence_id: Optional[str] = None,
) -> None:
    """Structured logging helper. Deliberately takes no free-form `extra`
    text field -- only IDs -- so there is no accidental path for a raw
    client note or model response to end up in a log line."""
    logger.log(
        level,
        event,
        extra={
            "correlation_id": correlation_id,
            "org_id": org_id,
            "job_id": job_id,
            "report_id": report_id,
            "evidence_id": evidence_id,
            "event": event,
        },
    )


class QuotaExceededError(RuntimeError):
    def __init__(self, org_id: str, limit: int, window_seconds: int):
        super().__init__(f"org '{org_id}' exceeded quota of {limit} calls per {window_seconds}s")
        self.org_id = org_id
        self.limit = limit
        self.window_seconds = window_seconds


class QuotaTracker(ABC):
    @abstractmethod
    def check_and_increment(self, org_id: str) -> None:
        """Raises QuotaExceededError if org_id is already at quota;
        otherwise records one unit of usage and returns normally."""


@dataclass
class InMemoryQuotaTracker(QuotaTracker):
    """Fixed-window per-org quota, process-local.

    Sufficient for a single worker process and for tests. A multi-worker
    production deployment should back this with a shared store (Redis
    INCR+EXPIRE is the standard approach) behind the same QuotaTracker
    interface -- callers depend only on the ABC, never on this class.
    """

    limit: int = 100
    window_seconds: int = 3600
    _usage: dict[str, list[float]] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def check_and_increment(self, org_id: str) -> None:
        now = time.time()
        with self._lock:
            timestamps = [t for t in self._usage.get(org_id, []) if now - t < self.window_seconds]
            if len(timestamps) >= self.limit:
                self._usage[org_id] = timestamps
                raise QuotaExceededError(org_id, self.limit, self.window_seconds)
            timestamps.append(now)
            self._usage[org_id] = timestamps
