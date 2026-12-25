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
    history_changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.pattern: Pattern | None = None
        self._drag = None  # (on/off being painted, last piece bit, last cell index)
        self._dirty = False
        self.riff: tuple[float, ...] | None = None  # strength of the guitar at each 16th, shown as a row above the drums
        self._before: Pattern | None = None  # pattern as it was when the current drag began
        self._undo: list[Pattern] = []
        self._redo: list[Pattern] = []
        self.setMinimumHeight(ROW_H * len(PIECES) + 8)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(Qt.PointingHandCursor)

    def _top(self) -> int:
        return ROW_H + 6 if self.riff else 0

    def _fit_height(self):
        self.setMinimumHeight(self._top() + ROW_H * len(PIECES) + 8)

    def sizeHint(self):
        return QSize(600, self._top() + ROW_H * len(PIECES) + 8)

    def set_riff(self, riff: tuple[float, ...] | None):
        """Show what Groovee heard the guitar play (or None). It must cover exactly the pattern's bars."""
        if riff is not None and (not self.pattern or len(riff) != 16 * len(self.pattern)):
            riff = None
        self.riff = tuple(riff) if riff else None
        self._fit_height()
        self.updateGeometry(); self.update()

    def set_pattern(self, pattern: Pattern | None):
        """Show a new beat (generated or from favorites); edits to the previous one can't be undone."""
        self.pattern = pattern
        if self.riff and (not pattern or len(self.riff) != 16 * len(pattern)):
            self.riff = None; self._fit_height()
        self._undo.clear(); self._redo.clear()
        self.update()
        self.history_changed.emit()

    # -- undo / redo ----------------------------------------------------
    def can_undo(self) -> bool:
        return bool(self._undo)

    def can_redo(self) -> bool:
        return bool(self._redo)

    def undo(self):
        if self._undo:
            self._redo.append(self.pattern)
            self._restore(self._undo.pop())

    def redo(self):
        if self._redo:
            self._undo.append(self.pattern)
            self._restore(self._redo.pop())

    def _restore(self, pattern: Pattern):
        self.pattern = pattern
        self.update()
        self.history_changed.emit()
        self.changed.emit(self.pattern)

    # -- geometry (shared by painting and hit-testing) ------------------
    def _cell_w(self) -> float:
        bars = len(self.pattern) if self.pattern else 1
        gaps = bars * 3 * BEAT_GAP + (bars - 1) * BAR_GAP
        return max(4.0, min(MAX_CELL, (self.width() - LABEL_W - gaps - 4) / (bars * 16)))

    def _x(self, bar: int, step: int) -> float:
        return LABEL_W + (bar * 16 + step) * self._cell_w() + (bar * 3 + step // 4) * BEAT_GAP + bar * BAR_GAP

    def cell_rect(self, bit: int, bar: int, step: int) -> QRect:
        w = self._cell_w()
        return QRect(round(self._x(bar, step)), 4 + self._top() + bit * ROW_H, max(1, round(w) - 1), ROW_H - 2)

    def riff_rect(self, bar: int, step: int) -> QRect:
        w = self._cell_w()
        return QRect(round(self._x(bar, step)), 4, max(1, round(w) - 1), ROW_H - 2)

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
    # Press on a cell to flip it; keep the button down and drag along the row to paint every cell
    # you cross with the same on/off state. The beat restarts once, on release.
    def _nearest_index(self, bit: int, x: float) -> int:
        """Cell index (bar*16+step) in a row closest to x, so gaps between cells don't break a drag."""
        n = len(self.pattern) * 16
        return min(range(n), key=lambda i: abs(self.cell_rect(bit, i // 16, i % 16).center().x() - x))

    def _nearest_row(self, y: float) -> int:
        return min(len(PIECES) - 1, max(0, int((y - 4 - self._top()) // ROW_H)))

    def _set(self, bit: int, index: int, on: bool):
        bar, step = divmod(index, 16)
        mask = self.pattern[bar][step]
        new = mask | (1 << bit) if on else mask & ~(1 << bit)
        if new != mask:
            bars = [list(b) for b in self.pattern]
            bars[bar][step] = new
            self.pattern = tuple(tuple(b) for b in bars)
            self._dirty = True
            self.update()

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        hit = self.cell_at(e.position().toPoint())
        if hit is None:
            return
        bit, bar, step = hit
        value = not self.pattern[bar][step] & (1 << bit)
        self._drag = (value, bit, bar * 16 + step)
        self._dirty = False
        self._before = self.pattern
        self._set(bit, bar * 16 + step, value)

    def mouseMoveEvent(self, e):
        if self._drag is None or not self.pattern:
            return
        value, last_bit, last_idx = self._drag
        bit = self._nearest_row(e.position().y())
        idx = self._nearest_index(bit, e.position().x())
        n = max(abs(idx - last_idx), abs(bit - last_bit))
        for k in range(1, n + 1):  # walk the straight line from the last cell so fast drags leave no gaps
            self._set(last_bit + round((bit - last_bit) * k / n), last_idx + round((idx - last_idx) * k / n), value)
        self._drag = (value, bit, idx)

    def mouseReleaseEvent(self, e):
        if self._drag is None:
            return
        self._drag = None
        if self._dirty:
            self._dirty = False
            self._undo.append(self._before); self._redo.clear()  # the whole drag is one undo step
            self.history_changed.emit()
            self.changed.emit(self.pattern)

    # -- painting -------------------------------------------------------
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QColor("#b9b8cf"))
        if not self.pattern:
            p.drawText(self.rect().adjusted(4, 0, 0, 0), Qt.AlignVCenter, "Pick a style and press Generate.")
            return
        if self.riff:
            p.setPen(QColor("#ffb62e"))
            p.drawText(QRect(0, 4, LABEL_W - 6, ROW_H - 2), Qt.AlignVCenter, "guitar")
            for bar in range(len(self.pattern)):
                for step in range(16):
                    v = self.riff[bar * 16 + step]
                    p.setPen(Qt.NoPen)
                    base = QColor("#2b2b3a")
                    hot = QColor("#ffb62e")
                    mix = lambda a, b: round(a + (b - a) * min(1.0, v))
                    p.setBrush(QColor(mix(base.red(), hot.red()), mix(base.green(), hot.green()), mix(base.blue(), hot.blue()))
                               if v > 0 else base)
                    p.drawRoundedRect(self.riff_rect(bar, step), 3, 3)
        for bit, name in enumerate(PIECES):
            p.setPen(QColor("#b9b8cf"))
            p.drawText(QRect(0, 4 + self._top() + bit * ROW_H, LABEL_W - 6, ROW_H - 2), Qt.AlignVCenter, name)
            for bar, steps in enumerate(self.pattern):
                for step in range(16):
                    r = self.cell_rect(bit, bar, step)
                    on = bool(steps[step] & (1 << bit))
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor(COLORS[name]) if on else QColor("#3a3a50" if step % 4 == 0 else "#2b2b3a"))
                    p.drawRoundedRect(r, 3, 3)
