#!/usr/bin/env bash
# DISTRUCTION tests, all as Force (32-bit ARM) code run in qemu-arm: the wrapper's host test, then the engine test.
set -euo pipefail
cd "$(dirname "$0")/.."
bash test/build_arm_test.sh
ZIG="${ZIG:-python3 -m ziglang}"
if [ "${ARCH:-armv7}" = aarch64 ]; then TGT="-target aarch64-linux-musl -ffp-contract=off"; QEMU=qemu-aarch64-static; OUTD=build/armtest64
else TGT="-target arm-linux-musleabihf -mcpu=generic+v7a+vfp3d16-d32-neon+thumb2 -ffp-contract=off"; QEMU=qemu-arm-static; OUTD=build/armtest; fi
OUT=$OUTD
OBJS=$(ls $OUT/*.o | grep -v -e host_test.o -e vst2_wrap.o -e dsp_test_main.o -e wrap_patch.o)
$ZIG c++ $TGT -O2 -g -std=gnu++11 -fno-exceptions -fno-rtti -Isrc -Ithird_party/mutable -Ibuild -Ithird_party/mpc-vst-plugins/wrapper -c test/dsp_test.cc -o $OUT/dsp_test_main.o
$ZIG c++ $TGT -static $OBJS $OUT/dsp_test_main.o -lm -o $OUT/dsp_test
$QEMU $OUT/dsp_test
