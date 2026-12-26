#!/usr/bin/env bash
# Builds the Lua of the plugin: lua and luac as one program each, with their libraries inside.
#   native/lua/build.sh OUT ABI...     # ABI: arm64-v8a, x86_64 (with the NDK) or host, to try it
# Everything comes from its own site and is checked against the SHA-256 below.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$1/src"; out=$(cd "$1" && pwd); shift
lua=lua-5.4.9 lpeg=lpeg-1.1.0 lfs=luafilesystem-1_8_0 cjson=lua-cjson-2.1.0.14 linenoise=linenoise-2.0
while read -r sum name url; do
    curl -sSfL --retry 5 --retry-all-errors -o "$out/src/$name.tar.gz" "$url"
    echo "$sum  $out/src/$name.tar.gz" | sha256sum -c --quiet
    tar xzf "$out/src/$name.tar.gz" -C "$out/src"
done <<E2
2335b6c582a52654f94612bf10d2f4672805d05329aa6568b1d8cd9e5c6fb8e6 $lua https://www.lua.org/ftp/$lua.tar.gz
4b155d67d2246c1ffa7ad7bc466c1ea899bbc40fef0257cc9c03cecbaed4352a $lpeg https://www.inf.puc-rio.br/~roberto/lpeg/$lpeg.tar.gz
16d17c788b8093f2047325343f5e9b74cccb1ea96001e45914a58bbae8932495 $lfs https://github.com/lunarmodules/luafilesystem/archive/refs/tags/v1_8_0.tar.gz
14cac5c7a4520b33449a1fc961344556b8b6a2a2c6b739b0e46e3002e6e605bc $cjson https://github.com/openresty/lua-cjson/archive/refs/tags/2.1.0.14.tar.gz
97ad7d4041e11d7fa395819fd773c1892dea89e5292342378a8345692ce89c29 $linenoise https://github.com/antirez/linenoise/archive/refs/tags/2.0.tar.gz
E2
cd "$out/src"
# Android 9, 10 and 11 forbid apps TCSAFLUSH, and with it the console did not work. It also loses what was
# typed or pasted before the prompt; what was typed while a command ran ends with a new line, not with a return.
sed -i 's/TCSAFLUSH/TCSADRAIN/; s/^    case ENTER: /    case 10: case ENTER: /' $linenoise/linenoise.c
[ "$(grep -c 'TCSADRAIN\|case 10: case ENTER:' $linenoise/linenoise.c)" = 3 ] || { echo "linenoise has changed"; exit 1; }
{
    echo '#include <stddef.h>'
    echo 'extern const char om_re[]; extern const size_t om_re_size;'
    echo 'const char om_re[] = {'; od -An -v -tu1 "$lpeg/re.lua" | sed 's/  */,/g; s/^,//; s/$/,/'; echo '};'
    echo 'const size_t om_re_size = sizeof om_re;'
} > om_re.c
core=$(ls $lua/src/*.c | grep -v '/luac\?\.c$')
extra="$lpeg/lpcap.c $lpeg/lpcode.c $lpeg/lpcset.c $lpeg/lpprint.c $lpeg/lptree.c $lpeg/lpvm.c $lfs/src/lfs.c $cjson/lua_cjson.c $cjson/strbuf.c $cjson/fpconv.c $linenoise/linenoise.c $here/om.c om_re.c"
for abi in "$@"; do
    case $abi in
        arm64-v8a) cc="$ANDROID_NDK_LATEST_HOME/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android23-clang" ;;
        x86_64) cc="$ANDROID_NDK_LATEST_HOME/toolchains/llvm/prebuilt/linux-x86_64/bin/x86_64-linux-android23-clang" ;;
        host) cc=gcc ;;
    esac
    # Phones may have memory pages of 16 KB.
    flags="-O2 -fPIE -DNDEBUG -DLUA_USE_POSIX -I$lua/src -I$linenoise -I$here -ffunction-sections -fdata-sections"
    link="-pie -Wl,--gc-sections -Wl,-z,max-page-size=16384 -s -lm"
    mkdir -p "$out/$abi"
    # shellcheck disable=SC2086
    "$cc" $flags -include "$here/om.h" -DluaL_openlibs=om_openlibs -c $lua/src/lua.c -o "$out/$abi/main.o"
    # shellcheck disable=SC2086
    "$cc" $flags -include "$here/om.h" $core $extra "$out/$abi/main.o" $link -o "$out/$abi/lua"
    # shellcheck disable=SC2086
    "$cc" $flags -include "$here/om.h" $core $lua/src/luac.c $link -o "$out/$abi/luac"
    rm "$out/$abi/main.o"
    ls -l "$out/$abi"
done
