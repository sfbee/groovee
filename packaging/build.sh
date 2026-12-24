#!/usr/bin/env bash
# Build Groovee.app (Apple Silicon) and a zip to hand to bandmates.
set -euo pipefail
cd "$(dirname "$0")/.."
.venv/bin/python packaging/make_samples.py
rm -rf build dist
.venv/bin/pyinstaller --noconfirm --clean packaging/groovee.spec
(cd dist && ditto -c -k --keepParent Groovee.app Groovee.zip)
du -sh dist/Groovee.app dist/Groovee.zip
