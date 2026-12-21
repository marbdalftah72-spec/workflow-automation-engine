"""Retry policies with exponential backoff."""
from __future__ import annotations

import time
from dataclasses import dataclass


@dataclass
class RetryPolicy:
    max_attempts: int = 1
    base_delay: float = 0.0
    multiplier: float = 2.0
    max_delay: float = 30.0

    def delay_for(self, attempt):
        """Delay before retry number `attempt` (1-based retry index)."""
        if self.base_delay <= 0:
            return 0.0
        return min(self.base_delay * (self.multiplier ** (attempt - 1)), self.max_delay)

    @classmethod
    def from_step(cls, step):
        return cls(max_attempts=max(1, int(step.retries) + 1),
                   base_delay=float(step.retry_delay or 0.0))


def execute_with_retry(func, policy, sleeper=time.sleep, on_retry=None):
    """Call func() until success or attempts exhausted.

    Returns (result, attempts). Re-raises the last exception on failure,
    with an `attempts` attribute attached when possible.
    """
    attempts = 0
    while True:
        attempts += 1
        try:
            return func(), attempts
        except Exception as exc:
            if attempts >= policy.max_attempts:
                try:
                    exc.attempts = attempts
                except Exception:
                    pass
                raise
            if on_retry:
                on_retry(attempts, exc)
            delay = policy.delay_for(attempts)
            if delay > 0:
                sleeper(delay)
