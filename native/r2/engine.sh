#!/bin/sh
# radare2, r2ghidra and the processors of Ghidra, for build.sh, which runs this in Alpine. CI keeps the
# result until this file changes.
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

quiet() { # quiet NAME COMMAND...: its output only if it fails
    name=$1; shift
    echo "$name…"
    "$@" > "$name.log" 2>&1 || { grep -nE "error|ERROR|undefined" "$name.log" | head -40; tail -40 "$name.log"; exit 1; }
}
# Without what a decompiler does not need: scripts, debugger, network, screens and tests.
CFLAGS=$flags quiet setup-radare2 meson setup radare2/build radare2 --prefix $prefix --libdir lib --buildtype plain --default-library shared --strip --wrap-mode nodownload \
    -Dwant_qjs=false -Dwant_panels=false -Dwant_mmc=false -Dwant_zydis=false -Duse_webui=false -Denable_tests=false -Denable_r2r=false \
    -Ddebugger=false -Dnetwork=false
quiet build-radare2 ninja -C radare2/build install
# The build of r2ghidra asks the program of radare2 where things are. It is not installed.
export PKG_CONFIG_PATH=$prefix/lib/pkgconfig PATH="$prefix/bin:$PATH" LD_LIBRARY_PATH=$prefix/lib
CFLAGS=$flags CXXFLAGS=$flags quiet setup-r2ghidra meson setup r2ghidra/build r2ghidra --prefix $prefix --libdir lib --buildtype plain --wrap-mode nodownload
quiet build-r2ghidra meson compile -C r2ghidra/build core_r2ghidra sleighc
mkdir -p $prefix/lib/radare2/$r2 $prefix/sleigh $prefix/licenses
built() { # built REGEX: the file with that name among the ones just built
    found=$(find $work/r2ghidra/build -type f -regex ".*/$1" | head -1)
    [ "$found" ] || { echo "There is no $1:"; find $work/r2ghidra/build -type f ! -name '*.o' | grep -v meson-; exit 1; } >&2
    echo "$found"
}
plugin=$(built '\(lib\)?core_r2ghidra\.so[.0-9]*')
sleighc=$(built sleighc)
cp "$plugin" $prefix/lib/radare2/$r2/core_r2ghidra.so
rm -rf $prefix/bin

# Only the processors of phones and computers, in the variants that r2ghidra chooses (ArchMap.cpp).
processors=r2ghidra/subprojects/ghidra-native/src/Processors
for file in AARCH64/AARCH64 ARM/ARM7_le x86/x86 x86/x86-64 Dalvik/Dalvik_Base Dalvik/Dalvik_DEX_Nougat Dalvik/Dalvik_DEX_Oreo \
    Dalvik/Dalvik_DEX_Pie Dalvik/Dalvik_DEX_Android10 Dalvik/Dalvik_DEX_Android12; do
    echo "$processors/${file%/*}/data/languages/${file#*/}.slaspec"
done > specs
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
