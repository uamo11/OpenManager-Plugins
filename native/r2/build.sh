#!/bin/sh
# Builds the engine of the R2 Decompiler plugin: radare2 and r2ghidra (LGPL-3.0), and r2om, the
# program of r2om.c that OpenManager talks to. For the machine it runs on, in the Alpine of the plugin.
#   native/r2/build.sh OUT            # needs docker
#   native/r2/build.sh OUT api        # only prints the parts of the sources that r2om.c depends on
set -eu
here=$(cd "$(dirname "$0")" && pwd)
r2=6.2.6
r2_sum=1a0e09c0f781337ae8cd3f4a1d295ac64344d0b019031f75755dbc8e246b9f8a
ghidra=6.2.6
ghidra_sum=4fe9aeb4ab226b6b552b5d61a284f9b6b08b20579bbac1bcaa6785bfe957991f

if [ ! -f /etc/alpine-release ]; then
    mkdir -p "$1"; out=$(cd "$1" && pwd)
    exec docker run --rm -v "$here:/native:ro" -v "$out:/out" alpine:3.25 sh /native/build.sh /out "${2:-all}"
fi

apk add -q --no-progress curl tar xz
work=/tmp/r2
mkdir -p $work/radare2 $work/r2ghidra
fetch() { # fetch NAME VERSION SHA256
    curl -fsSL --retry 3 -o "$work/$1.tar.xz" "https://github.com/radareorg/$1/releases/download/$2/$1-$2.tar.xz"
    echo "$3  $work/$1.tar.xz" | sha256sum -c -
    tar -xf "$work/$1.tar.xz" -C "$work/$1" --strip-components=1
}
fetch radare2 $r2 $r2_sum
fetch r2ghidra $ghidra $ghidra_sum

if [ "${2:-all}" = api ]; then
    show() { echo "=== $1"; shift; "$@" || true; }
    cd $work/radare2
    show r2-tree ls . subprojects
    show r2-options cat meson_options.txt
    show r2-prefix grep -rn "R2_PREFIX\|R2_LIBR_PLUGINS\|R2_NOPLUGINS" libr/util libr/core/core.c libr/core/libs.c libr/include/r_userconf.h.in
    show r2-libs cat libr/core/libs.c
    show core grep -nE "r_core_(new|free|init|fini|file_open|bin_load|cmd|call|seek|loadlibs|anal_all|flag_get)[a-z0-9_]*\(|R_CORE_LOADLIBS" libr/include/r_core.h
    show bin grep -nE "R_API .*r_bin_(get|name|cur|symbol|open|options|string)[a-z0-9_]*\(" libr/include/r_bin.h
    for s in r_bin_addr_t r_bin_name_t r_bin_section_t r_bin_import_t r_bin_symbol_t r_bin_string_t r_bin_info_t r_bin_object_t; do
        show "struct $s" sed -n "/^typedef struct $s/,/^}/p" libr/include/r_bin.h
    done
    show anal grep -nE "R_API .*(refs_|_function|get_fcn|ref_type)[a-z0-9_]*\(|R_ANAL_REF_TYPE" libr/include/r_anal.h
    for s in r_anal_function_t r_anal_ref_t; do show "struct $s" sed -n "/^typedef struct $s/,/^}/p" libr/include/r_anal.h; done
    show flag grep -nE "R_API .*r_flag_get[a-z0-9_]*\(" libr/include/r_flag.h
    show flag-item sed -n "/^typedef struct r_flag_item_t/,/^}/p" libr/include/r_flag.h
    show json cat libr/include/r_util/r_json.h
    show vec grep -nE "define R_VEC_(FOREACH|TYPE)|define RVecType|RVec##|_length|_free" libr/include/r_vec.h
    show sandbox grep -rn "R_SANDBOX_GRAIN\|sandbox.grain" libr/include libr/core/cconfig.c
    show plugins sed -n "1,400p" meson.build
    cd $work/r2ghidra
    show ghidra-tree ls . src subprojects ghidra ghidra-processors
    show ghidra-meson cat meson.build
    show ghidra-options cat meson_options.txt
    show ghidra-files find . -name "*.wrap" -o -name "*.ldefs" -o -name "*.slaspec" -o -name "LICENSE*" -o -name "COPYING*"
    show ghidra-home grep -rn -i -A12 "sleighhome" src
    exit
fi
echo "Not written yet" >&2
exit 1
