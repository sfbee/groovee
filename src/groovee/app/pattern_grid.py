from PySide6.QtCore import QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QSizePolicy, QWidget

from ..data.tokens import Pattern
from ..drums.vocab import PIECES

LABEL_W = 92
ROW_H = 20
BAR_GAP = 12
BEAT_GAP = 4
MAX_CELL = 22
COLORS = {"kick": "#e8553d", "snare": "#f2b134", "hat_closed": "#5fb0e5", "hat_open": "#7fd1b9",
          "crash": "#c58af9", "ride": "#a3d977", "tom": "#f58fb0"}


class PatternGrid(QWidget):
    """Piano-roll style view of a Pattern. Click a cell to toggle that drum hit."""

    changed = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.pattern: Pattern | None = None
        self.setMinimumHeight(ROW_H * len(PIECES) + 8)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)

    def sizeHint(self):
        return QSize(600, ROW_H * len(PIECES) + 8)

    def set_pattern(self, pattern: Pattern | None):
        self.pattern = pattern
        self.update()

    # -- geometry (shared by painting and hit-testing) ------------------
    def _cell_w(self) -> float:
        bars = len(self.pattern) if self.pattern else 1
        gaps = bars * 3 * BEAT_GAP + (bars - 1) * BAR_GAP
        return max(4.0, min(MAX_CELL, (self.width() - LABEL_W - gaps - 4) / (bars * 16)))

    def _x(self, bar: int, step: int) -> float:
        return LABEL_W + (bar * 16 + step) * self._cell_w() + (bar * 3 + step // 4) * BEAT_GAP + bar * BAR_GAP

    def cell_rect(self, bit: int, bar: int, step: int) -> QRect:
        w = self._cell_w()
        return QRect(round(self._x(bar, step)), 4 + bit * ROW_H, max(1, round(w) - 1), ROW_H - 2)

    def cell_at(self, pos):
        if not self.pattern:
            return None
        for bit in range(len(PIECES)):
            for bar in range(len(self.pattern)):
                for step in range(16):
                    if self.cell_rect(bit, bar, step).contains(pos):
                        return bit, bar, step
        return None

    # -- interaction ----------------------------------------------------
    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        hit = self.cell_at(e.position().toPoint())
        if hit is None:
            return
        bit, bar, step = hit
        bars = [list(b) for b in self.pattern]
        bars[bar][step] ^= 1 << bit
        self.pattern = tuple(tuple(b) for b in bars)
        self.update()
        self.changed.emit(self.pattern)

    # -- painting -------------------------------------------------------
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QColor("#cccccc"))
        if not self.pattern:
            p.drawText(self.rect().adjusted(4, 0, 0, 0), Qt.AlignVCenter, "Pick a style and press Generate.")
            return
        for bit, name in enumerate(PIECES):
            p.setPen(QColor("#cccccc"))
            p.drawText(QRect(0, 4 + bit * ROW_H, LABEL_W - 6, ROW_H - 2), Qt.AlignVCenter, name)
            for bar, steps in enumerate(self.pattern):
                for step in range(16):
                    r = self.cell_rect(bit, bar, step)
                    on = bool(steps[step] & (1 << bit))
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor(COLORS[name]) if on else QColor("#3a3a3a" if step % 4 == 0 else "#2e2e2e"))
                    p.drawRoundedRect(r, 3, 3)
