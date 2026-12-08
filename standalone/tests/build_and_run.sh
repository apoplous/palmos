#!/bin/sh
# Builds the ysfx library (pinned commit) and the headless Palmos host test, then runs it. Linux.
# Needs: git, cmake, ninja, g++, libfreetype-dev, libfontconfig-dev.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
WORK=${WORK:-$HERE/work}
YSFX_COMMIT=5c3452fee62583aa3d1b7e877d0c758c4024af89
mkdir -p "$WORK"
if [ ! -d "$WORK/ysfx" ]; then
  git clone https://github.com/JoepVanlier/ysfx "$WORK/ysfx"
  git -C "$WORK/ysfx" checkout -q $YSFX_COMMIT
  git -C "$WORK/ysfx" submodule update --init --depth 1 thirdparty/dr_libs
fi
# our patches to ysfx (strings in the saved state, see patches/)
for pt in "$HERE/.."/patches/*.patch; do
  git -C "$WORK/ysfx" apply --check "$pt" 2>/dev/null && git -C "$WORK/ysfx" apply "$pt"
done
cmake -S "$WORK/ysfx" -B "$WORK/ysfx/build" -G Ninja -DCMAKE_BUILD_TYPE=Release -DYSFX_PLUGIN=OFF -DYSFX_TESTS=OFF
cmake --build "$WORK/ysfx/build"
g++ -O2 -std=c++17 "$HERE/host_test.cpp" -I"$WORK/ysfx/include" "$WORK/ysfx/build/libysfx.a" \
    -lfreetype -lfontconfig -lpthread -ldl -o "$WORK/palmos_host_test"
python3 -c "
import wave, struct, math, random
random.seed(1); w = wave.open('$WORK/clap.wav', 'w'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100)
w.writeframes(b''.join(struct.pack('<h', int(20000*random.uniform(-1, 1)*math.exp(-i/2000))) for i in range(11025)))"
"$WORK/palmos_host_test" "$ROOT/Palmos.jsfx" "$WORK" "$WORK/clap.wav"
