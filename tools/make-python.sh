#!/bin/bash
# Prepares the Python that ships inside myPod (resources/python), so the iPod helper needs no Python or internet on the user's Mac.
#   Source: a relocatable standalone CPython (the python-build-standalone builds that uv manages).
#   usage: make-python.sh [arm64|x64]   arm64 -> resources/python, x64 (Intel; needs Rosetta on Apple Silicon) -> resources/python-x64
#   Adds pygpod (iPod database), mutagen (tags), Pillow (album art), pyusb + libusb-package (reconnect). Pure copy plus pip: no compiling.
# Needs: uv (brew install uv) and a managed Python (uv python install 3.15, or cpython-3.15-macos-x86_64-none). About 25 MB each, git-ignored.
set -euo pipefail
cd "$(dirname "$0")/.."
case "${1:-arm64}" in
  arm64) CPU=aarch64; OUT=resources/python ;;
  x64) CPU=x86_64; OUT=resources/python-x64 ;;
  *) echo "usage: $0 [arm64|x64]" >&2; exit 1 ;;
esac
SRC_BIN=$(uv python find --no-project "cpython-3.15-macos-$CPU-none")
SRC=$(cd "$(dirname "$SRC_BIN")/.." && pwd -P)
case "$SRC" in */cpython-*-macos-$CPU-*) ;; *) echo "Not a standalone macOS $CPU CPython: $SRC" >&2; exit 1;; esac
VER=$("$SRC_BIN" -c 'import sys; print("%d.%d" % sys.version_info[:2])')

rm -rf "$OUT"
mkdir -p "$OUT"
cp -R "$SRC/bin" "$SRC/lib" "$OUT/"
cd "$OUT"
SP=lib/python$VER/site-packages

# one real executable (copies of symlinks would duplicate 40 MB), no extra scripts
mv "bin/python$VER" bin/python3
find bin -mindepth 1 ! -name python3 -exec rm -rf {} +

# what the helper does not need
rm -rf lib/python$VER/{test,idlelib,tkinter,turtledemo,ensurepip,pydoc_data,lib2to3,config-*,EXTERNALLY-MANAGED}
rm -rf lib/{tcl*,tk*,itcl*,thread*,pkgconfig} lib/python$VER/lib-dynload/{_tkinter,_test,_xxtestfuzz}*.so
rm -f lib/*.dylib lib/*.a                             # the executable is self-contained: no libpython or Tcl/Tk libraries needed
rm -rf lib/python$VER/{profiling,unittest}
rm -rf "$SP"/{pip*,setuptools*,pkg_resources*,_distutils_hack*,distutils-precedence.pth}
find . -name __pycache__ -prune -exec rm -rf {} +   # Python must never write these into the signed app
find . -name '*.pyi' -delete

cd ../..
uv pip install --python "$OUT/bin/python3" --target "$OUT/$SP" --no-cache "pygpod[tags,artwork]" pyusb libusb-package >/dev/null
rm -rf "$OUT/$SP"/bin "$OUT/$SP"/share
find "$OUT" -name __pycache__ -prune -exec rm -rf {} +

PYTHONDONTWRITEBYTECODE=1 "$OUT/bin/python3" -c "import pygpod, mutagen, PIL, usb, libusb_package; print('python', __import__('sys').version.split()[0], '| pygpod', pygpod.__version__, '| Pillow', PIL.__version__)"
du -sh "$OUT" | cut -f1
