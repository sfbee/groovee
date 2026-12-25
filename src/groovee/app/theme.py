from PySide6.QtGui import QColor, QPalette

COLORS = {
    "bg": "#16161d", "panel": "#20202b", "panel2": "#2b2b3a", "border": "#3b3b50",
    "text": "#ecebf5", "muted": "#8d8ba3",
    "coral": "#ff5a4d", "amber": "#ffb62e", "teal": "#2fd0b5", "violet": "#9b7bff", "pink": "#ff6fa8",
}
C = COLORS

STYLESHEET = f"""
QWidget {{ color: {C['text']}; }}
QMainWindow, QDialog {{ background: {C['bg']}; }}
QLabel#title {{ font-size: 30px; font-weight: 800; color: {C['amber']}; }}
QLabel#busy {{ color: {C['teal']}; font-weight: 600; }}

QPushButton {{ background: {C['panel2']}; border: 1px solid {C['border']}; border-radius: 9px; padding: 7px 14px; }}
QPushButton:hover {{ border-color: {C['teal']}; background: #323246; }}
QPushButton:pressed {{ background: {C['panel']}; }}
QPushButton:disabled {{ color: {C['muted']}; background: {C['panel']}; border-color: {C['panel2']}; }}
QPushButton#generate {{ font-size: 28px; font-weight: 800; padding: 22px; border: none; border-radius: 16px; color: white;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {C['coral']}, stop:1 #ff8a3d); }}
QPushButton#generate:hover:!disabled {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #ff7468, stop:1 #ffa05c); }}
QPushButton#generate:disabled {{ background: {C['panel2']}; color: {C['muted']}; }}
QPushButton[accent="teal"] {{ background: #174f4a; border-color: {C['teal']}; }}
QPushButton[accent="pink"] {{ background: #5a2540; border-color: {C['pink']}; }}
QPushButton[accent="violet"] {{ background: #3a2f6b; border-color: {C['violet']}; }}
QPushButton[accent="amber"] {{ background: #5a4210; border-color: {C['amber']}; }}
QPushButton[accent="ghost"] {{ background: transparent; border-color: {C['border']}; }}
QPushButton[accent]:hover:!disabled {{ border-color: white; }}
QPushButton[accent]:disabled {{ background: {C['panel']}; border-color: {C['panel2']}; color: {C['muted']}; }}

QCheckBox {{ spacing: 7px; }}
QCheckBox::indicator {{ width: 17px; height: 17px; border-radius: 5px; border: 1px solid {C['border']}; background: {C['panel']}; }}
QCheckBox::indicator:hover {{ border-color: {C['teal']}; }}
QCheckBox::indicator:checked {{ background: {C['teal']}; border-color: {C['teal']}; }}

QComboBox, QSpinBox, QLineEdit, QPlainTextEdit, QListWidget, QTableWidget {{
    background: {C['panel']}; border: 1px solid {C['border']}; border-radius: 8px; padding: 4px 8px;
    selection-background-color: {C['coral']}; selection-color: white; }}
QComboBox:hover, QSpinBox:hover, QLineEdit:focus, QPlainTextEdit:focus {{ border-color: {C['teal']}; }}
QComboBox QAbstractItemView {{ background: {C['panel']}; border: 1px solid {C['border']}; selection-background-color: {C['coral']}; }}
QListWidget {{ padding: 4px; }}
QListWidget::item:selected {{ background: {C['coral']}; border-radius: 5px; }}

QProgressBar {{ background: {C['panel']}; border: 1px solid {C['border']}; border-radius: 7px; height: 14px; text-align: center; color: {C['text']}; }}
QProgressBar::chunk {{ border-radius: 6px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {C['teal']}, stop:1 {C['amber']}); }}

QScrollArea {{ border: 1px solid {C['border']}; border-radius: 8px; background: {C['panel']}; }}
QScrollBar:vertical {{ background: {C['panel']}; width: 12px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {C['panel2']}; border-radius: 5px; min-height: 24px; }}
QScrollBar::handle:vertical:hover {{ background: {C['teal']}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QToolTip {{ background: {C['panel2']}; color: {C['text']}; border: 1px solid {C['teal']}; padding: 4px; }}
"""


def _palette() -> QPalette:
    p = QPalette()
    roles = {
        QPalette.Window: "bg", QPalette.WindowText: "text", QPalette.Base: "panel", QPalette.AlternateBase: "panel2",
        QPalette.Text: "text", QPalette.Button: "panel2", QPalette.ButtonText: "text",
        QPalette.ToolTipBase: "panel2", QPalette.ToolTipText: "text", QPalette.Highlight: "coral",
        QPalette.HighlightedText: "text", QPalette.PlaceholderText: "muted", QPalette.Link: "teal",
    }
    for role, name in roles.items():
        p.setColor(role, QColor(C[name]))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        p.setColor(QPalette.Disabled, role, QColor(C["muted"]))
    return p


def apply(app) -> None:
    """Colourful dark theme for the whole app. Fusion keeps every widget drawing the same on every Mac."""
    app.setStyle("Fusion")
    app.setPalette(_palette())
    app.setStyleSheet(STYLESHEET)


def accent(button, name: str):
    """Colour a button: name is teal, pink, violet, amber or ghost (see the stylesheet)."""
    button.setProperty("accent", name)
    return button
