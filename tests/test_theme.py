from PySide6.QtCore import QtMsgType, qInstallMessageHandler
from PySide6.QtWidgets import QApplication, QPushButton

from groovee.app import theme


def test_stylesheet_parses_without_warnings():
    app = QApplication.instance() or QApplication([])
    seen = []
    qInstallMessageHandler(lambda kind, ctx, msg: seen.append(msg))
    try:
        app.setStyleSheet(theme.STYLESHEET)
        b = QPushButton("x"); b.setProperty("accent", "teal"); b.ensurePolished()
    finally:
        qInstallMessageHandler(None)
        app.setStyleSheet("")
    assert not [m for m in seen if "parse" in m.lower()], seen


def test_apply_sets_a_dark_fusion_theme():
    class App:
        def __init__(self):
            self.style = self.palette = self.sheet = None

        def setStyle(self, name): self.style = name
        def setPalette(self, p): self.palette = p
        def setStyleSheet(self, s): self.sheet = s

    app = App()
    theme.apply(app)
    assert app.style == "Fusion"
    assert app.palette.window().color().lightness() < 90 and app.palette.windowText().color().lightness() > 180
    assert app.sheet == theme.STYLESHEET


def test_palette_colours_are_valid_hex():
    for name, value in theme.COLORS.items():
        assert value.startswith("#") and len(value) == 7, name
        int(value[1:], 16)
