# PyInstaller spec. Run via packaging/build.sh
from pathlib import Path

root = Path(SPECPATH).parent

a = Analysis(
    [str(root / "packaging" / "groovee_entry.py")],
    pathex=[str(root / "src")],
    hiddenimports=["rtmidi", "sounddevice"],
    excludes=["tkinter", "matplotlib", "torchvision", "torchaudio", "PySide6.QtWebEngineCore",
              "PySide6.QtWebEngineWidgets", "PySide6.Qt3DCore", "PySide6.QtQuick", "PySide6.QtQml"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="Groovee", console=False, target_arch="arm64")
coll = COLLECT(exe, a.binaries, a.datas, name="Groovee")
app = BUNDLE(coll, name="Groovee.app", bundle_identifier="app.groovee",
             info_plist={"NSHighResolutionCapable": True, "CFBundleDisplayName": "Groovee",
                         "LSMinimumSystemVersion": "12.0",
                         "NSMicrophoneUsageDescription": "Groovee listens to your guitar through the audio interface so it can write drums that fit your riff."})
