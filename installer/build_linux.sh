#!/usr/bin/env bash
set -euo pipefail
VERSION="${1:-1.0.0}"
PYTHON="${PYTHON:-python3.12}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

echo "1/4 Building the page (nuxt generate)"
(cd frontend && npm ci && npm run generate)

echo "2/4 Preparing Python"
"$PYTHON" -m venv build/venv
build/venv/bin/python -m pip install --upgrade pip
build/venv/bin/python -m pip install -r requirements.txt pyinstaller==6.13.0
build/venv/bin/python installer/make_icon.py build/icons

echo "3/4 Bundling the game (PyInstaller)"
build/venv/bin/python -m PyInstaller --noconfirm --clean --distpath dist --workpath build/pyinstaller installer/twenty.spec

echo "4/4 Making the AppImage"
APPDIR=build/AppDir
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/lib" "$APPDIR/usr/share/applications" "$APPDIR/usr/share/icons/hicolor/256x256/apps"
cp -r dist/TwentyQuestions "$APPDIR/usr/lib/twenty-questions"
install -m 755 installer/linux/AppRun "$APPDIR/AppRun"
cp installer/linux/twenty-questions.desktop "$APPDIR/twenty-questions.desktop"
cp installer/linux/twenty-questions.desktop "$APPDIR/usr/share/applications/"
cp build/icons/twenty-questions.png "$APPDIR/twenty-questions.png"
cp build/icons/twenty-questions.png "$APPDIR/usr/share/icons/hicolor/256x256/apps/"

TOOL="${APPIMAGETOOL:-}"
if [ -z "$TOOL" ]; then
  TOOL=build/appimagetool-x86_64.AppImage
  if [ ! -x "$TOOL" ]; then
    curl -fsSL -o "$TOOL" https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage
    chmod +x "$TOOL"
  fi
fi
ARCH=x86_64 APPIMAGE_EXTRACT_AND_RUN=1 "$TOOL" "$APPDIR" "dist/TwentyQuestions-$VERSION.AppImage"
echo "Done: dist/TwentyQuestions-$VERSION.AppImage"
