import sys

from PySide6.QtWidgets import QApplication

from .. import settings as settings_store
from ..ableton.midi_port import MidiPortSender
from ..audio.player import Player
from ..engine import Engine
from ..favorites import Favorites
from . import theme
from .main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Groovee")
    theme.apply(app)
    engine = Engine(settings_store.load())
    win = MainWindow(engine, Player(), Favorites(), midi_sender=MidiPortSender())
    win.resize(700, 780)
    win.show()
    win.start()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
