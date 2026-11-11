#!/usr/bin/env bash
# Reproducible cross-build of the Windows installer on Ubuntu 24.04 using Wine.
# This is exactly how the shipped KharchaBook-Lite-Setup-2.2.0.exe was produced.
#   bash packaging/build_installer_linux.sh [work_dir]
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd); WORK=$(readlink -f "${1:-$ROOT/.winbuild}"); mkdir -p "$WORK"
export WINEPREFIX="$WORK/wineprefix" WINEDEBUG=-all

python3 "$ROOT/packaging/check_build_version.py"

echo "== tools: wine (64+32 bit), nsis"
if ! command -v makensis >/dev/null || ! command -v wine >/dev/null; then
  sudo dpkg --add-architecture i386; sudo apt-get update -q
  sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -q --no-install-recommends wine64 wine wine32:i386 nsis
fi

echo "== Windows CPython 3.12 (conda-forge win-64) via micromamba"
if [ ! -x "$WORK/winpy/python.exe" ]; then
  curl -sSL -o "$WORK/mm.tar.bz2" https://conda.anaconda.org/conda-forge/linux-64/micromamba-2.0.5-0.tar.bz2
  mkdir -p "$WORK/mm" && tar -xjf "$WORK/mm.tar.bz2" -C "$WORK/mm"
  MAMBA_ROOT_PREFIX="$WORK/mroot" "$WORK/mm/bin/micromamba" create -y --platform win-64 -p "$WORK/winpy" -c conda-forge python=3.12
  echo "== Windows wheels: PyInstaller, openpyxl, reportlab"
  pip download -q -d "$WORK/wheels" --platform win_amd64 --python-version 3.12 --only-binary=:all: \
      "pyinstaller>=6.10,<7" -r "$ROOT/requirements.txt" pywin32-ctypes pefile
  for w in "$WORK"/wheels/*.whl; do python3 -m zipfile -e "$w" "$WORK/winpy/Lib/site-packages/"; done
fi
[ -d "$WINEPREFIX/drive_c" ] || wineboot -i >/dev/null 2>&1
export WINEPATH="Z:$(echo "$WORK/winpy/Library/bin" | tr / '\\')"   # lets PyInstaller find sqlite3.dll, libexpat, openssl

echo "== PyInstaller (one-folder, windowed)"
rm -rf "$ROOT/dist/KharchaBook" "$ROOT/build"
(cd "$ROOT" && wine "$WORK/winpy/python.exe" -m PyInstaller --noconfirm --clean --distpath dist --workpath build packaging/KharchaBook.spec 2>&1 | cat | tail -3)

echo "== NSIS installer"
VER=$(sed -n "s/^VERSION='\(.*\)'/\1/p" "$ROOT/app.py")
(cd "$ROOT/packaging" && makensis -V2 -DVERSION="$VER" KharchaBook.nsi)
echo "== Browser preview"
python3 "$ROOT/packaging/build_preview.py"
echo "== Backend tests"
(cd "$ROOT" && python3 -m unittest discover -s tests) || exit 1
ls -la "$ROOT"/dist/*.exe "$ROOT"/dist/*.html
echo "Test with: bash packaging/test_installer_wine.sh dist/KharchaBook-Lite-Setup-$VER.exe <original v1 app.py> $WORK"
echo "      and: bash packaging/test_v22_wine.sh (see header for arguments)"
