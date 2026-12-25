import math
import time

from PySide6.QtCore import QPointF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget

TAU = 2 * math.pi
N_PADS = 8
PERIOD_S = 2.0       # seconds for the sticks to go once round
GLOW_ARC = 1.3       # radians a pad keeps glowing after a stick has hit it
PAD_COLORS = ("#ff5a4d", "#ffb62e", "#2fd0b5", "#9b7bff")
IDLE_PAD = QColor("#34344a")
STICK = QColor("#f0d3a6")
STICK_TIP = QColor("#ffb62e")


def stick_angles(phase: float) -> tuple[float, float]:
    """Angles (radians, 0 = first pad, turning clockwise) of the two drumsticks; they stay opposite each other."""
    a = (phase % 1.0) * TAU
    return a, (a + math.pi) % TAU


def pad_glow(phase: float, pad: int) -> float:
    """1.0 the moment a stick reaches a pad, fading to 0 as the stick moves on; 0 before it arrives."""
    target = pad * TAU / N_PADS
    best = 0.0
    for theta in stick_angles(phase):
        past = (theta - target) % TAU
        if past < GLOW_ARC:
            best = max(best, 1.0 - past / GLOW_ARC)
    return best


def _mix(a: QColor, b: QColor, t: float) -> QColor:
    return QColor(round(a.red() + (b.red() - a.red()) * t), round(a.green() + (b.green() - a.green()) * t),
                  round(a.blue() + (b.blue() - a.blue()) * t))


class DrumSpinner(QWidget):
    """Busy indicator: two drumsticks go round a ring of drum pads, and each pad lights up as it is hit."""

    def __init__(self, size: int = 64, parent=None):
        super().__init__(parent)
        self._size = size
        self.setFixedSize(size, size)
        self.phase = 0.0
        self.running = False
        self._last = time.monotonic()
        self._timer = QTimer(self); self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)

    def sizeHint(self):
        return QSize(self._size, self._size)

    # -- animation -----------------------------------------------------
    def start(self):
        self.running = True
        self._resume()

    def stop(self):
        self.running = False
        self._timer.stop()

    def _resume(self):
        if self.running and not self._timer.isActive():
            self._last = time.monotonic()
            self._timer.start()

    def showEvent(self, e):
        self._resume()
        super().showEvent(e)

    def hideEvent(self, e):
        self._timer.stop()  # no point animating (or waking the CPU) when nobody can see it
        super().hideEvent(e)

    def _tick(self):
        now = time.monotonic()
        self.advance(now - self._last)
        self._last = now

    def advance(self, seconds: float):
        self.phase = (self.phase + seconds / PERIOD_S) % 1.0
        self.update()

    # -- painting ------------------------------------------------------
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        s = self._size
        c = QPointF(s / 2, s / 2)
        ring = s * 0.36
        pad_r = s * 0.075

        def at(theta: float, r: float) -> QPointF:  # theta 0 is straight up
            return QPointF(c.x() + r * math.sin(theta), c.y() - r * math.cos(theta))

        p.setPen(QPen(QColor("#2c2c3d"), max(1.0, s * 0.03)))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(c, ring, ring)  # the drum head
        for pad in range(N_PADS):
            glow = pad_glow(self.phase, pad)
            colour = QColor(PAD_COLORS[pad % len(PAD_COLORS)])
            centre = at(pad * TAU / N_PADS, ring)
            if glow > 0:
                ripple = QColor(colour); ripple.setAlphaF(0.65 * glow)
                p.setPen(QPen(ripple, max(1.0, s * 0.025))); p.setBrush(Qt.NoBrush)
                p.drawEllipse(centre, pad_r * (1 + (1 - glow) * 1.4), pad_r * (1 + (1 - glow) * 1.4))
            p.setPen(Qt.NoPen); p.setBrush(_mix(IDLE_PAD, colour, glow))
            p.drawEllipse(centre, pad_r * (1 + 0.25 * glow), pad_r * (1 + 0.25 * glow))
        for theta in stick_angles(self.phase):
            hit = abs(math.cos(theta * N_PADS / 2)) ** 8  # 1 at a pad, near 0 between pads
            p.setPen(QPen(STICK, max(1.5, s * 0.045), Qt.SolidLine, Qt.RoundCap))
            p.drawLine(at(theta, s * 0.07), at(theta, ring))
            p.setPen(Qt.NoPen); p.setBrush(STICK_TIP)
            tip = s * 0.04 * (1 + 0.8 * hit)
            p.drawEllipse(at(theta, ring), tip, tip)
        p.setBrush(QColor("#ecebf5")); p.setPen(Qt.NoPen)
        p.drawEllipse(c, s * 0.035, s * 0.035)  # where the sticks meet
