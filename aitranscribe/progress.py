"""Làm mượt tiến trình giữa hai lần mô hình báo kết quả (không phụ thuộc giao diện)."""
import math
import time


class Smooth:
    """Giá trị 0..1 luôn tăng: tiến dần tới mốc kế tiếp theo thời gian dự kiến, không vượt mốc."""

    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.reset()

    def reset(self):
        self.base = self.ceiling = self.shown = 0.0
        self.seconds = 0.0
        self.eta = -1.0
        self.started = self.updated = self.clock()

    def set(self, base: float, ceiling: float, seconds: float, eta: float = -1.0):
        self.base, self.ceiling = base, max(base, ceiling)
        self.seconds, self.eta = seconds, eta
        self.updated = self.clock()

    def value(self) -> float:
        guess = self.base
        if self.seconds > 0:
            r = (self.clock() - self.updated) / self.seconds
            part = 0.9 * r if r < 1 else 0.9 + 0.09 * (1 - math.exp(1 - r))
            guess += (self.ceiling - self.base) * part
        self.shown = min(1.0, max(self.shown, guess))
        return self.shown

    def elapsed(self) -> float:
        return self.clock() - self.started

    def remaining(self) -> float:
        """Giây còn lại ước tính; âm nghĩa là chưa biết."""
        if self.eta < 0:
            return -1.0
        return max(1.0, self.eta - (self.clock() - self.updated))


def clock_text(seconds: float) -> str:
    seconds = int(max(0, seconds))
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def span_text(seconds: float) -> str:
    seconds = int(round(max(0, seconds)))
    if seconds < 60:
        return f"{seconds} giây"
    m, s = divmod(seconds, 60)
    if m < 60:
        return f"{m} phút {s:02d} giây"
    h, m = divmod(m, 60)
    return f"{h} giờ {m:02d} phút"
