#!/usr/bin/env bash
# Build the NFS Most Wanted (2012) DSX plugin and its helper (32-bit, i686).
# Needs MinGW-w64 for 32-bit: i686-w64-mingw32-g++ and i686-w64-mingw32-gcc
# (MSYS2: pacman -S mingw-w64-i686-gcc).
set -e
cd "$(dirname "$0")"

find_tool() {
  local name="$1"
  if command -v "$name" >/dev/null 2>&1; then command -v "$name"; return; fi
  for p in /c/msys64/mingw32/bin /mingw32/bin \
           /c/Users/"$USER"/AppData/Local/Microsoft/WinGet/Packages; do
    if [ -d "$p" ]; then
      find "$p" -maxdepth 6 -name "$name" 2>/dev/null | head -1 | grep . && return
    fi
  done
}

CXX=$(find_tool i686-w64-mingw32-g++.exe)
CC=$(find_tool i686-w64-mingw32-gcc.exe)
if [ -z "$CXX" ] || [ -z "$CC" ]; then
  echo "32-bit MinGW-w64 (i686-w64-mingw32-g++/gcc) not found" >&2
  exit 1
fi

PATH="$(dirname "$CXX"):$PATH"
export PATH
mkdir -p build
"$CXX" -O2 -shared -static -o build/NFSMW2012DualSenseTriggers.asi main.cpp \
  -Wl,--enable-stdcall-fixup -luser32 -lpsapi
"$CC" -O2 -static -mwindows -o build/NFSMW2012DSXHelper.exe dsxhelper.c -lws2_32
echo "built $(pwd)/build/NFSMW2012DualSenseTriggers.asi and $(pwd)/build/NFSMW2012DSXHelper.exe"
