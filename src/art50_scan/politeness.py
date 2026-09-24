"""robots.txt and the per-domain rate limit.

Rate limit (decided with the product owner, 2026-09-24): at most one top-level
request per second per domain. The robots.txt fetch and the homepage navigation
each count; the browser's own subresource requests for that one page load do not.
A domain gets one page load per attempt and at most one retry.

robots.txt follows RFC 9309: a 4xx means no rules (allowed); a 5xx means the
site could not say, which is treated as a full disallow; the scanner's token and
"*" are both honoured.
"""
from __future__ import annotations

import time
import urllib.error
import urllib.request
import urllib.robotparser
from dataclasses import dataclass
from typing import Callable

from art50_scan import ROBOTS_TOKEN, USER_AGENT

MIN_INTERVAL_S = 1.0
ROBOTS_TIMEOUT_S = 10.0


class RateLimiter:
    """Blocks until at least MIN_INTERVAL_S has passed since the last request to the same domain."""

    def __init__(self, interval: float = MIN_INTERVAL_S, clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep):
        self.interval, self._clock, self._sleep = interval, clock, sleep
        self._last: dict[str, float] = {}

    def wait(self, domain: str) -> None:
        last = self._last.get(domain)
        if last is not None:
            gap = self._clock() - last
            if gap < self.interval:
                self._sleep(self.interval - gap)
        self._last[domain] = self._clock()


@dataclass
class RobotsVerdict:
    allowed: bool
    reason: str
    reachable: bool = True


def check_robots(robots_url: str, page_url: str, fetch: Callable[[str], tuple[int, str]] | None = None) -> RobotsVerdict:
    """Whether ROBOTS_TOKEN may fetch page_url. `fetch` returns (status, body); injectable for tests."""
    try:
        status, body = (fetch or _fetch)(robots_url)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        return RobotsVerdict(False, f"robots.txt unreachable: {type(e).__name__}", reachable=False)
    if status >= 500:
        return RobotsVerdict(False, f"robots.txt returned {status}; treated as disallow (RFC 9309)")
    if status >= 400:
        return RobotsVerdict(True, f"robots.txt returned {status}; no rules (RFC 9309)")
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(body.splitlines())
    if rp.can_fetch(ROBOTS_TOKEN, page_url):
        return RobotsVerdict(True, "allowed by robots.txt")
    return RobotsVerdict(False, "disallowed by robots.txt")


def _fetch(url: str) -> tuple[int, str]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=ROBOTS_TIMEOUT_S) as r:  # follows up to urllib's redirect limit
            return r.status, r.read(512_000).decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
