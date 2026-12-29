#!/bin/sh
# radare2, r2ghidra and the processors of Ghidra, for build.sh, which runs this in Alpine.
#   engine.sh OUT      # OUT/root is what is installed, OUT/files the source code
set -eu
out=$1
r2=6.2.6
r2_sum=1a0e09c0f781337ae8cd3f4a1d295ac64344d0b019031f75755dbc8e246b9f8a
ghidra=6.2.6
ghidra_sum=4fe9aeb4ab226b6b552b5d61a284f9b6b08b20579bbac1bcaa6785bfe957991f
prefix=/root/.om-r2
work=/tmp/r2
flags="-O2 -ffile-prefix-map=$work=."
# The same bytes for the same sources: the plugin only accepts the SHA-256 it was written with.
export SOURCE_DATE_EPOCH=1767225600 LC_ALL=C TZ=UTC
apk add -q --no-progress build-base linux-headers meson pkgconf python3 curl tar xz findutils
rm -rf "$out"
mkdir -p "$out/files" $work/radare2 $work/r2ghidra

fetch() { # fetch NAME VERSION SHA256
    curl -fsSL --retry 3 -o "$out/files/$1-$2.tar.xz" "https://github.com/radareorg/$1/releases/download/$2/$1-$2.tar.xz"
    echo "$3  $out/files/$1-$2.tar.xz" | sha256sum -c -
    tar -xf "$out/files/$1-$2.tar.xz" -C "$work/$1" --strip-components=1
}
fetch radare2 $r2 $r2_sum
fetch r2ghidra $ghidra $ghidra_sum
cd $work

show() { echo "=== $1"; shift; "$@" || true; }
show size grep -n "size" radare2/libr/include/r_bin.h
show cbin grep -rnE "sym(bol)?->[a-z]*size|symbol_size" radare2/libr/core/cbin.c
show lib grep -nE "R_LIB_LOAD_|r_lib_open|r_lib_load_paths" radare2/libr/include/r_lib.h
show pdg sed -n '100,420p' r2ghidra/src/core_ghidra.cpp
show archs sed -n '1,330p' r2ghidra/src/ArchMap.cpp
show sleigh cat r2ghidra/ghidra/meson.build r2ghidra/ghidra-processors.txt.x86arm
show sleighc grep -n "sleighc\|executable" -A6 r2ghidra/subprojects/ghidra-native/meson.build
show ldefs grep -hE "slafile=| id=" r2ghidra/subprojects/ghidra-native/src/Processors/ARM/data/languages/ARM.ldefs r2ghidra/subprojects/ghidra-native/src/Processors/Dalvik/data/languages/Dalvik.ldefs
echo "=== end"

quiet() { # quiet NAME COMMAND...: its output only if it fails
    name=$1; shift
    echo "$name…"
    "$@" > "$name.log" 2>&1 || { grep -nE "error|ERROR|undefined" "$name.log" | head -40; tail -40 "$name.log"; exit 1; }
}
# Without what a decompiler does not need: scripts, debugger, network, screens and tests.
CFLAGS=$flags quiet setup-radare2 meson setup radare2/build radare2 --prefix $prefix --libdir lib --buildtype plain --default-library shared --strip --wrap-mode nodownload \
    -Dcli=disabled -Dwant_qjs=false -Dwant_panels=false -Dwant_mmc=false -Dwant_zydis=false -Duse_webui=false -Denable_tests=false -Denable_r2r=false \
    -Ddebugger=false -Dnetwork=false
quiet build-radare2 ninja -C radare2/build install
export PKG_CONFIG_PATH=$prefix/lib/pkgconfig
CFLAGS=$flags CXXFLAGS=$flags quiet setup-r2ghidra meson setup r2ghidra/build r2ghidra --prefix $prefix --libdir lib --buildtype plain --wrap-mode nodownload
quiet build-r2ghidra meson compile -C r2ghidra/build core_r2ghidra sleighc
mkdir -p $prefix/lib/radare2/$r2 $prefix/sleigh $prefix/licenses
cp "$(find r2ghidra/build -name core_r2ghidra.so -type f)" $prefix/lib/radare2/$r2/
sleighc=$work/$(find r2ghidra/build -name sleighc -type f)

# Only the processors of phones and computers.
processors=r2ghidra/subprojects/ghidra-native/src/Processors
for file in AARCH64/AARCH64 x86/x86 x86/x86-64 ARM/ARM4t_le ARM/ARM5t_le ARM/ARM6_le ARM/ARM7_le ARM/ARM8_le ARM/ARM8m_le; do
    echo "$processors/${file%/*}/data/languages/${file#*/}.slaspec"
done > specs
ls $processors/Dalvik/data/languages/*.slaspec >> specs
# shellcheck disable=SC2016
quiet sleigh xargs -P "$(nproc)" -a specs -I{} sh -c '"$0" "$1" "$2/$(basename "$1" .slaspec).sla"' "$sleighc" {} $prefix/sleigh
for processor in AARCH64 ARM Dalvik x86; do
    find $processors/$processor/data/languages -maxdepth 1 \( -name '*.ldefs' -o -name '*.pspec' -o -name '*.cspec' \) ! -name 'AppleSilicon*' -exec cp {} $prefix/sleigh/ \;
done

cp radare2/COPYING.md $prefix/licenses/radare2.md
cp r2ghidra/LICENSE.md $prefix/licenses/r2ghidra.md
cp r2ghidra/COPYING $prefix/licenses/GPL-3.0.txt
cp r2ghidra/LESSER.md $prefix/licenses/LGPL-3.0.md
cp r2ghidra/subprojects/ghidra-native/LICENSE $prefix/licenses/ghidra-Apache-2.0.txt
cp -a $prefix "$out/root"
chmod -R a+rwX "$out"
