from PySide6.QtCore import QThread, Signal

from ..engine import Engine


class TrainWorker(QThread):
    progress = Signal(float)
    finished_ok = Signal()
    failed = Signal(str)

    def __init__(self, engine: Engine, parent=None):
        super().__init__(parent)
        self.engine = engine

    def run(self):
        try:
            self.engine.refresh_library()
            self.engine.ensure_trained(self.progress.emit)
            self.finished_ok.emit()
        except Exception as e:  # surface plain-English failure to the UI
            self.failed.emit(str(e))


class DescribeWorker(QThread):
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, describer, text: str, styles: list[str], parent=None):
        super().__init__(parent)
        self.describer, self.text, self.styles = describer, text, styles

    def run(self):
        try:
            self.done.emit(self.describer(self.text, self.styles))
        except Exception as e:  # DescribeError carries a plain-English message
            self.failed.emit(str(e))
