#!/bin/sh
# Builds the portable Palmos.exe (Windows x64) with the MinGW-w64 cross compiler, on Linux.
# Needs: git, cmake, ninja, python3, g++-mingw-w64-x86-64-posix (Debian / Ubuntu package names).
# Output: build/Palmos.exe   (one file: Palmos.jsfx, the icon and all libraries are inside)
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/.." && pwd)
WORK=${WORK:-$HERE/build}
YSFX_COMMIT=5c3452fee62583aa3d1b7e877d0c758c4024af89
MINIAUDIO_COMMIT=877ea4a7c2601c7b0f2a44e83dfac42e6470fea6
CXX=x86_64-w64-mingw32-g++-posix
CC=x86_64-w64-mingw32-gcc-posix
RC=x86_64-w64-mingw32-windres
mkdir -p "$WORK"

# third-party sources, pinned
if [ ! -d "$WORK/ysfx" ]; then
  git clone https://github.com/JoepVanlier/ysfx "$WORK/ysfx"
  git -C "$WORK/ysfx" checkout -q $YSFX_COMMIT
  git -C "$WORK/ysfx" submodule update --init --depth 1 thirdparty/dr_libs
fi
# our patches to ysfx (strings in the saved state, see patches/)
for pt in "$HERE"/patches/*.patch; do
  git -C "$WORK/ysfx" apply --check "$pt" 2>/dev/null && git -C "$WORK/ysfx" apply "$pt"
done
if [ ! -d "$WORK/miniaudio" ]; then
  git clone https://github.com/mackron/miniaudio "$WORK/miniaudio"
  git -C "$WORK/miniaudio" checkout -q $MINIAUDIO_COMMIT
fi

# ysfx for Windows
cmake -S "$WORK/ysfx" -B "$WORK/ysfx-win" -G Ninja -DCMAKE_TOOLCHAIN_FILE="$HERE/cmake/mingw64.cmake" \
      -DCMAKE_BUILD_TYPE=Release -DYSFX_PLUGIN=OFF -DYSFX_TESTS=OFF
cmake --build "$WORK/ysfx-win"

# Palmos.jsfx as a C array
python3 - "$ROOT/Palmos.jsfx" "$WORK/palmos_jsfx.h" <<'PY'
import sys
data = open(sys.argv[1], 'rb').read()
with open(sys.argv[2], 'w') as f:
    f.write('// generated from Palmos.jsfx by build_windows.sh\n#pragma once\n#include <cstddef>\n')
    f.write('static const unsigned char palmos_jsfx[] = {\n')
    for i in range(0, len(data), 24):
        f.write(','.join(str(b) for b in data[i:i+24]) + ',\n')
    f.write('};\nstatic const size_t palmos_jsfx_len = %d;\n' % len(data))
PY

$RC -I"$HERE/res" "$HERE/res/app.rc" -O coff -o "$WORK/app_res.o"
$CC -O2 -c "$HERE/src/audio_impl.c" -I"$WORK/miniaudio" -o "$WORK/audio_impl.o"
$CXX -O2 -std=c++17 -municode -mwindows -static \
     -I"$HERE/src" -I"$WORK" -I"$WORK/miniaudio" -I"$WORK/ysfx/include" \
     "$HERE/src/win_main.cpp" "$HERE/src/engine.cpp" "$WORK/audio_impl.o" "$WORK/app_res.o" \
     "$WORK/ysfx-win/libysfx.a" \
     -lgdi32 -luser32 -lcomdlg32 -lshell32 -lwinmm -lole32 -luuid -lshlwapi -lavrt -lksuser \
     -o "$WORK/Palmos.exe"
x86_64-w64-mingw32-strip "$WORK/Palmos.exe"
ls -la "$WORK/Palmos.exe"

# licence texts of everything inside the exe (shipped with each release)
{
  echo "Palmos Standalone - licences of the third-party software inside Palmos.exe"
  echo "Palmos itself: GNU General Public License v3 or later (LICENSE)."
  for f in "ysfx (Apache-2.0)|$WORK/ysfx/LICENSE" "WDL / EEL2 / LICE|$WORK/ysfx/thirdparty/WDL/LICENSE.txt" \
           "dr_libs|$WORK/ysfx/thirdparty/dr_libs/LICENSE" "stb|$WORK/ysfx/thirdparty/stb/LICENSE" "miniaudio|$WORK/miniaudio/LICENSE"; do
    name=${f%%|*}; file=${f#*|}
    printf '\n\n==============================================================================\n%s\n==============================================================================\n\n' "$name"
    cat "$file"
  done
  printf '\n\n==============================================================================\nJSON for Modern C++ (MIT)\n==============================================================================\n\n'
  sed -n '/SPDX-FileCopyrightText/,/SPDX-License-Identifier/p' "$WORK/ysfx/thirdparty/json/json.hpp" | head -5
  echo "Licensed under the MIT License <http://opensource.org/licenses/MIT>."
} > "$WORK/THIRD_PARTY_LICENSES.txt"

# the headless tests, for a real Windows machine (CI): build/tests/*.exe
if [ "$1" = "tests" ]; then
  mkdir -p "$WORK/tests"
  for t in host_test engine_test; do
    src="$HERE/tests/$t.cpp"; extra=""
    [ $t = engine_test ] && extra="$HERE/src/engine.cpp"
    $CXX -O2 -std=c++17 -static -I"$HERE/src" -I"$WORK/ysfx/include" "$src" $extra "$WORK/ysfx-win/libysfx.a" \
         -lgdi32 -luser32 -lcomdlg32 -lshell32 -lwinmm -lole32 -luuid -lshlwapi -o "$WORK/tests/$t.exe"
  done
  cp "$ROOT/Palmos.jsfx" "$WORK/tests/"
  ls -la "$WORK/tests"
fi
