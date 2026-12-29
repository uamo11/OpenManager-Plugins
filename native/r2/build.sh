#!/bin/sh
# Builds the engine of the R2 Decompiler plugin: radare2 and r2ghidra (LGPL-3.0), and r2om, the
# program of r2om.c that OpenManager talks to. For the machine it runs on, in the Alpine of the plugin.
#   sh native/r2/build.sh OUT [engine]      # needs docker; engine: only the part that takes long
# OUT gets r2om-ARCH.tar.xz, which is unpacked in /root/.om-r2, the source of everything in it, and
# in OUT/work the engine, used again if it is there, and what smoke.py tests.
set -eu
if [ ! -f /etc/alpine-release ]; then
    here=$(cd "$(dirname "$0")" && pwd)
    mkdir -p "$1/work"; out=$(cd "$1" && pwd)
    alpine() { docker run --rm -v "$here:/native:ro" -v "$out:/out" alpine:3.25 sh "$@"; }
    [ -d "$out/work/engine/root" ] || alpine /native/engine.sh /out/work/engine
    [ "${2:-}" = engine ] || alpine /native/build.sh /out
    exit
fi

out=$1
arch=$(uname -m)
prefix=/root/.om-r2
export SOURCE_DATE_EPOCH=1767225600 LC_ALL=C TZ=UTC
apk add -q --no-progress build-base pkgconf tar xz clang lld
cp -a "$out/work/engine/root" $prefix
mkdir -p $prefix/bin
export PKG_CONFIG_PATH=$prefix/lib/pkgconfig
show() { echo "=== $1"; shift; "$@" || true; }
mkdir /tmp/look
for name in radare2 r2ghidra; do mkdir /tmp/look/$name; tar -xf "$out"/work/engine/files/$name-*.tar.xz -C /tmp/look/$name --strip-components=1; done
show reloc grep -n "typedef struct r_bin_reloc_t" -A24 /tmp/look/radare2/libr/include/r_bin.h
show elf sed -n '110,200p;540,625p;1165,1215p;2280,2350p' /tmp/look/radare2/libr/bin/p/bin_elf.inc.c
show plt grep -rnEi "plt" /tmp/look/radare2/libr/bin/format/elf/elf.c /tmp/look/radare2/libr/core/cbin.c /tmp/look/radare2/libr/core/canal.c
echo "=== end"
# shellcheck disable=SC2046
gcc -std=gnu11 -O2 -ffile-prefix-map=/native=. -Wall -Wextra -Wno-unused-parameter -D_FORTIFY_SOURCE=2 -fstack-protector-strong \
    -o $prefix/bin/r2om /native/r2om.c $(pkg-config --cflags --libs r_core) -Wl,-rpath,'$ORIGIN/../lib' -s
$prefix/bin/r2om --version

# What is only for developers or for the terminal of radare2.
cd $prefix
du -sk lib/* share/radare2/*/* sleigh | sort -n
rm -rf include lib/pkgconfig share/man share/doc share/zsh
for name in www cons hud panels fortunes scripts zigns; do rm -rf share/radare2/*/$name; done
find lib -name '*.a' -delete
find lib -name '*.so*' -type f -exec strip --strip-unneeded {} +
cat > licenses/README.txt <<OM_END
r2om (OpenManager), radare2 and r2ghidra are free software under the LGPL-3.0; the decompiler of
Ghidra, inside r2ghidra, has the Apache-2.0 licence. They come without any warranty.
https://github.com/radareorg/radare2
https://github.com/radareorg/r2ghidra
The source code of this build, with the scripts that build it, is r2om-source.tar in the same release:
https://github.com/uamo11/OpenManager-Plugins/releases
The libraries are apart, in lib, so that they can be replaced by others.
OM_END
chmod -R u=rwX,go=rX .

# The same bytes for the same files: the plugin only accepts the SHA-256 it was written with.
archive() { tar --sort=name --mtime=@$SOURCE_DATE_EPOCH --owner=0 --group=0 --numeric-owner -C "$1" -cf - .; }
archive $prefix | xz -9e -T1 > "$out/r2om-$arch.tar.xz"
mkdir /tmp/source
cp "$out"/work/engine/files/* /native/* /tmp/source/
chmod -R u=rwX,go=rX /tmp/source
archive /tmp/source > "$out/r2om-source.tar"

# The same code for every architecture: smoke.py asks r2om about each one.
samples=$out/work/samples
rm -rf "$samples"; mkdir -p "$samples"; cd "$samples"
for target in aarch64 x86_64 armv7a i686; do
    clang --target=$target-linux-gnu -O1 -fPIC -shared -nostdlib -fuse-ld=lld -o lib$target.so /native/sample.c
done
# Where a double would lose the last digits of the addresses.
clang --target=aarch64-linux-gnu -O1 -fPIC -shared -nostdlib -fuse-ld=lld -Wl,--image-base=0x7fedcba987650000 -o libhigh.so /native/sample.c
clang --target=x86_64-pc-windows-msvc -O1 -c -o /tmp/pe.obj /native/sample.c
lld-link /dll /noentry /force:unresolved /export:om_add /export:om_sum /out:sample.dll /tmp/pe.obj
clang --target=wasm32 -O1 -nostdlib -Wl,--no-entry -Wl,--export-all -Wl,--allow-undefined -o sample.wasm /native/sample.c
cat > /tmp/look.c <<'OM_END'
#include <r_core.h>
int main(int argc, char **argv) {
	int i;
	RCore *core = r_core_new ();
	r_config_set_i (core->config, "scr.color", 0);
	r_core_loadlibs (core, R_CORE_LOADLIBS_ALL, NULL);
	r_core_file_open (core, argv[1], R_PERM_R, 0);
	r_core_bin_load (core, argv[1], UT64_MAX);
	for (i = 2; i < argc; i++) {
		char *text = r_core_cmd_str (core, argv[i]);
		printf ("--- %s\n%s\n", argv[i], text? text: "");
		free (text);
	}
	fflush (stdout);
	_exit (0);
}
OM_END
tar -xf "$out"/work/engine/files/radare2-*.tar.xz -C /tmp/look/radare2 --strip-components=1
cp -a "$out/work/engine/root/include" $prefix/include; mkdir -p $prefix/lib/pkgconfig; cp "$out"/work/engine/root/lib/pkgconfig/* $prefix/lib/pkgconfig/
# shellcheck disable=SC2046
gcc -w -o /tmp/look.bin /tmp/look.c $(pkg-config --cflags --libs r_core) -Wl,-rpath,$prefix/lib
for target in aarch64 armv7a i686 x86_64; do
    show "$target" env HOME=/tmp SLEIGHHOME=$prefix/sleigh /tmp/look.bin lib$target.so iS ir is ii aa aac aar afl axl "pd 60 @ section..text" "pd 24 @ section..plt" f
done
chmod -R a+rwX "$out"
ls -l "$out" "$samples"
