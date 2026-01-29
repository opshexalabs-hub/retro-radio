import random
from PyQt5.QtWidgets import QWidget
from PyQt5.QtCore import QTimer, QRect
from PyQt5.QtGui import QPainter, QColor

class NeonEqualizer(QWidget):
    def __init__(self, bars=28):
        super().__init__()
        self.bars = bars
        self.levels = [0.0] * bars
        self.volume = 0.8
        self.active = False

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick_safe)
        self.timer.start(80)

        self.setFixedHeight(48)

    def set_volume(self, value):
        self.volume = max(0.0, min(1.0, value / 100.0))

    def set_active(self, active):
        self.active = active

    def _tick_safe(self):
        try:
            if not self.active:
                self.levels = [l * 0.85 for l in self.levels]
            else:
                for i in range(self.bars):
                    target = random.uniform(0.25, 1.0) * self.volume
                    self.levels[i] += (target - self.levels[i]) * 0.4
            self.update()
        except Exception:
            pass

    def paintEvent(self, event):
        painter = QPainter(self)
        rect = self.rect()
        bar_w = rect.width() // self.bars

        on = QColor("#39ff14")
        off = QColor("#0b1f0b")

        for i, level in enumerate(self.levels):
            h = int(level * rect.height())
            r = QRect(i * bar_w + 2, rect.height() - h, bar_w - 4, h)
            painter.fillRect(r, on if h > 2 else off)
