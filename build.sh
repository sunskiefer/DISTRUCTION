#!/usr/bin/env bash
# Build DISTRUCTION for the Akai Force / MPC OS Gen1 (armv7-a hard-float, glibc <= 2.31).
#   ./build.sh                     (MPC_VST=../mpc-vst-plugins to use another framework checkout)
# Needs: python3 + Pillow + numpy, rsvg-convert (the knobs), a host gcc (for shadow_art) and Zig (pip install ziglang).
# Output: build/package/L'Cronx - VST - DISTRUCTION/  (skin + distruction.so) and build/pluginlist-entry.xml
set -euo pipefail
cd "$(dirname "$0")"
MPC_VST="${MPC_VST:-$PWD/third_party/mpc-vst-plugins}"
ZIG="${ZIG:-python3 -m ziglang}"
NAME="L'Cronx - VST - DISTRUCTION"
python3 tools/gen_params.py                      # params.json, src/param_ids.h, layout.conf from tools/spec.py
python3 tools/presets.py                         # the factory bank: presets.json
python3 -c "import sys; sys.path.insert(0, 'tools'); import art; art.browser_tile().save('art/tile.png')"
[ -f build/diagrams.json ] || bash test/run_tests.sh   # the TYPE diagrams come from the DSP, run as Force code
mkdir -p build/host
[ -x build/host/shadow_art ] || gcc -O2 -w -I"$MPC_VST/tools/vendor/force-shadow/tools" -x c -o build/host/shadow_art "$MPC_VST/tools/shadow_art.c" -lm
rm -rf build/skin
SHADOW_TITLE_FONT="$PWD/art/fonts/TitilliumWeb-SemiBold.ttf" SHADOW_ART="$PWD/build/host/shadow_art" python3 "$MPC_VST/tools/gen_vst.py" vst.json
python3 tools/post_skin.py "build/skin/$NAME/Plugin Skins" --preview build/preview
python3 tools/dedupe_pngs.py "build/skin/$NAME/Plugin Skins"
SRCS=$(python3 -c "import json; print(' '.join(json.load(open('vst.json'))['build']['sources']))")
CFLAGS=$(python3 -c "import json; print(' '.join(json.load(open('vst.json'))['build']['cflags']))")
COMMON="-O2 -fPIC -fvisibility=hidden -ffunction-sections -fdata-sections -DNDEBUG -w"
ARCH="${ARCH:-armv7}"          # ARCH=aarch64 ./build.sh: the Gen2 MPCs (MPC Live III, XL, One G2, Key 37 G2), as HOMICIDE
if [ "$ARCH" = aarch64 ]; then
  TGT="-target aarch64-linux-gnu.2.36 -ffp-contract=off"; BD=arm64; PKGROOT=build/package-aarch64
else
  TGT="-target arm-linux-gnueabihf.2.31 -mcpu=generic+v7a+vfp3d16-d32-neon+thumb2 -ffp-contract=off"; BD=arm; PKGROOT=build/package
fi
mkdir -p build/$BD
OBJS=""
for f in $SRCS; do
  o="build/$BD/$(echo "$f" | tr / _).o"
  $ZIG c++ $TGT $COMMON -std=gnu++11 -fno-exceptions -fno-rtti $CFLAGS -Ibuild -I"$MPC_VST/wrapper" -c "$f" -o "$o"
  OBJS="$OBJS $o"
done
$ZIG cc $TGT $COMMON -std=gnu11 -Ibuild -c "$MPC_VST/wrapper/vst2_wrap.c" -o build/$BD/vst2_wrap.o
printf '{\n  global: VSTPluginMain;\n  local: *;\n};\n' > build/$BD/exports.map
$ZIG c++ $TGT -shared -fPIC -Wl,--no-undefined -Wl,--version-script=build/$BD/exports.map -Wl,--gc-sections -Wl,-s \
  $OBJS build/$BD/vst2_wrap.o -lm -ldl -lpthread -o build/$BD/distruction.so
PKG="$PKGROOT/$NAME"
rm -rf "$PKGROOT" && mkdir -p "$PKG"
cp -r "build/skin/$NAME/." "$PKG/"
cp build/$BD/distruction.so "$PKG/"
echo "-> $PKG"
