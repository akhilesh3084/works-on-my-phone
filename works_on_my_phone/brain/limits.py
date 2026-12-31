"""Keeps us inside the free AI limits.

Google allows a number of calls and tokens per minute. We remember what we used in the last minute,
and wait when the next call would be too much. Waiting is free, being blocked is not.
"""

import time
from collections import deque


class MinuteLimit:
    def __init__(self, calls: int, tokens: int, clock=time.monotonic, sleep=time.sleep):
        self.calls, self.tokens = calls, tokens
        self.waited = 0.0  # seconds spent waiting, so that a try is not punished for it
        self._used: deque[tuple[float, int]] = deque()  # (when, tokens) of the last minute
        self._clock, self._sleep = clock, sleep

    def wait_for(self, tokens: int) -> None:
        """Wait until a call of this size fits, then count it."""
        while not self._fits(tokens):
            self.pause(max(0.1, self._used[0][0] + 60 - self._clock()))
        self._used.append((self._clock(), tokens))

    def pause(self, seconds: float) -> None:
        self._sleep(seconds)
        self.waited += seconds

    def _fits(self, tokens: int) -> bool:
        while self._used and self._used[0][0] <= self._clock() - 60:
            self._used.popleft()
        used = sum(size for _, size in self._used)
        return not self._used or (len(self._used) < self.calls and used + tokens <= self.tokens)
