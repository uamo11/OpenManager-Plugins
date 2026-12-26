# il2cpp FILE [OTHER] [OUTPUT] [GAME] [FILTER]: the classes and methods of a game made with Unity.
# FILE: its .apk (also .xapk, .apks, .apkm), or its libil2cpp.so with OTHER its global-metadata.dat.
engine=/root/.om-il2cpp/il2cpp-dumper
[ "$1" != --version ] || exec "$engine" --version
file=$1 other=$2 output=${3:-classes} variant=${4:-auto} filter=$5
[ -f "$file" ] || fail "$CHOOSE"
metadata=assets/bin/Data/Managed/Metadata/global-metadata.dat
game="$work/game"
mkdir "$game" || fail
abi= unity= mono=
take() { # take APK: what it has of the game, which may be split in several
    unzip -Z1 "$1" > "$work/list" 2> /dev/null || return 0
    if grep -q '^assets/bin/Data/' "$work/list"; then unity=true; fi
    if grep -q '^assets/bin/Data/Managed/.*\.dll$' "$work/list"; then mono=true; fi
    ! grep -qxF "$metadata" "$work/list" || unzip -qo "$1" "$metadata" -d "$game" || fail
    for kind in arm64-v8a armeabi-v7a x86_64 x86; do
        [ "$kind" != "$abi" ] || break
        if grep -qxF "lib/$kind/libil2cpp.so" "$work/list"; then
            rm -rf "${game:?}/lib"
            unzip -qo "$1" "lib/$kind/libil2cpp.so" -d "$game" || fail
            abi=$kind
            break
        fi
    done
}
first() { # first FILE...: the first one that is there
    for found in "$@"; do [ ! -f "$found" ] || { printf %s "$found"; return; }; done
}
folder=$(dirname "$file")
case $file in
    *.so)
        library=$file
        # Beside it, or where an unpacked APK has it.
        list=${other:-$(first "$folder/global-metadata.dat" "$folder/../../$metadata")}
        [ -f "$list" ] || fail "$PAIR"
        name=$(basename "$(cd "$folder" && pwd)") ;;
    *.dat)
        list=$file
        root="$folder/../../../../.."
        library=${other:-$(first "$folder/libil2cpp.so" "$root/lib/arm64-v8a/libil2cpp.so" "$root/lib/armeabi-v7a/libil2cpp.so" "$root/lib/x86_64/libil2cpp.so" "$root/lib/x86/libil2cpp.so")}
        [ -f "$library" ] || fail "$PAIR"
        name=$(basename "$(cd "$folder" && pwd)") ;;
    *)
        echo "$LOOKING"
        take "$file"
        unzip -Z1 "$file" 2> /dev/null | grep '\.apk$' > "$work/parts"
        while IFS= read -r part; do
            if unzip -qop "$file" "$part" > "$work/part.apk" < /dev/null; then take "$work/part.apk"; fi
            rm -f "$work/part.apk"
        done < "$work/parts"
        library="$game/lib/$abi/libil2cpp.so" list="$game/$metadata"
        if [ -z "$abi" ] || [ ! -f "$list" ]; then
            [ -z "$mono" ] || fail "$MONO"
            [ -z "$unity" ] || fail "$PARTS"
            fail "$NO_UNITY"
        fi
        name=$(basename "${file%.*}") ;;
esac
echo "libil2cpp.so${abi:+ ($abi)}: $(du -hL "$library" | cut -f1)"

all=false split=false code=off full=false
case $output in all) all=true ;; split) split=true ;; code) code=csharp ;; esac
set -- "$library" "$list" "$work/out" -c "$work/config.json"
[ "$variant" != codm ] || set -- "$@" --codm
for word in $filter; do
    case $word in
        *.dll) set -- "$@" --pseudo-include-assembly "$word" ;;
        *) set -- "$@" --pseudo-include-type "$word" ;;
    esac
done
if [ $code = csharp ] && [ -z "$filter" ]; then
    # The code of the game; of Unity and the rest, only the names.
    full=true
    set -- "$@" --pseudo-include-assembly Assembly-CSharp
fi
cat > "$work/config.json" <<OM_CONFIG
{"generateStruct": $all, "generateDummyDll": $all, "generateGenericsDump": $all, "splitDumpPerType": $split,
 "methodBodyMode": "$code", "csharpFullDump": $full, "requireAnyKey": false}
OM_CONFIG
mkdir "$work/out" || fail
# Its progress is seen as it works. Nothing to answer: it would wait for ever.
if ! "$engine" "$@" < /dev/null || [ ! -s "$work/out/Dump0/dump.cs" ]; then fail "$UNSUPPORTED"; fi
if [ -n "$filter" ] && ! grep -qE '(class|struct|enum|interface) ' "$work/out/Dump0/dump.cs"; then fail "$NO_MATCH $filter"; fi
out=$(free "$folder/$name (Il2Cpp)" "")
mv "$work/out/Dump0" "$out" || fail
echo "✓ $SAVED: $out"
[ -x /usr/local/bin/xdg-open ] || exit 0
# The editor opens it up to 20 MB.
if [ "$(stat -c %s "$out/dump.cs")" -le 20000000 ]; then xdg-open "$out/dump.cs"; else xdg-open "$out"; fi
