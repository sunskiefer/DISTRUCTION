#!/usr/bin/env bash
# The host test (mpc-vst-plugins tools/host_test.c) built for the Force's CPU (32-bit ARM, static, musl) and run in
# qemu-arm: the engine is tested as ARM code, no x86 build of the plugin.
set -euo pipefail
cd "$(dirname "$0")/.."
MV=third_party/mpc-vst-plugins
ZIG="${ZIG:-python3 -m ziglang}"
if [ "${ARCH:-armv7}" = aarch64 ]; then TGT="-target aarch64-linux-musl -ffp-contract=off"; QEMU=qemu-aarch64-static; OUTD=build/armtest64
else TGT="-target arm-linux-musleabihf -mcpu=generic+v7a+vfp3d16-d32-neon+thumb2 -ffp-contract=off"; QEMU=qemu-arm-static; OUTD=build/armtest; fi
OUT=$OUTD; mkdir -p $OUT
python3 $MV/tools/gen_vst.py vst.json --params-h >/dev/null
SRCS=$(python3 -c "import json; print(' '.join(json.load(open('vst.json'))['build']['sources']))")
OBJS=""
for f in $SRCS; do
  o="$OUT/$(echo "$f" | tr / _).o"
  if [ ! -f "$o" ] || [ "$f" -nt "$o" ] || [ src/param_ids.h -nt "$o" ] || [ src/dsp.h -nt "$o" ]; then
    $ZIG c++ $TGT -O2 -g -std=gnu++11 -fno-exceptions -fno-rtti -Isrc -Ithird_party/mutable -Ibuild -I$MV/wrapper -c "$f" -o "$o"
  fi
  OBJS="$OBJS $o"
done
$ZIG cc $TGT -O1 -g -std=gnu11 -Ibuild -c $MV/wrapper/vst2_wrap.c -o $OUT/vst2_wrap.o
$ZIG cc $TGT -O1 -g -std=gnu11 -Ibuild -c $MV/tools/host_test.c -o $OUT/host_test.o
$ZIG c++ $TGT -static $OBJS $OUT/vst2_wrap.o $OUT/host_test.o -lm -o $OUT/host_test
$QEMU $OUT/host_test
