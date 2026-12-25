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


class ListenWorker(QThread):
    """Records the guitar, then finds its note attacks. Emits (onsets, start_seconds)."""
    progress = Signal(float)
    done = Signal(object, float)
    failed = Signal(str)

    def __init__(self, recorder, bpm: int, bars: int, device: str, channel: int, parent=None):
        super().__init__(parent)
        self.recorder, self.bpm, self.bars, self.device, self.channel = recorder, bpm, bars, device, channel

    def run(self):
        from ..audio.recorder import SR, RecordError
        from ..audio.riff import detect_onsets
        try:
            audio = self.recorder.record(self.bpm, self.bars, device=self.device, channel=self.channel,
                                         count_in_bars=1, on_progress=self.progress.emit)
            onsets = detect_onsets(audio, SR)
            self.done.emit(onsets, 4 * 60.0 / self.bpm)
        except RecordError as e:
            self.failed.emit(str(e))
        except Exception:
            self.failed.emit("Something went wrong while listening. Check the input in Settings and try again.")
