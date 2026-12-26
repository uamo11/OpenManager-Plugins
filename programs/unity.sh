# il2cpp APK: writes the classes and methods of an app made with Unity, with their addresses.
[ "$1" != --version ] || { echo "Il2CppDumper 6.7.46"; exit; }
file=$1
[ -f "$file" ] || fail "il2cpp FILE.apk"
home=/root/.om-unity
metadata=assets/bin/Data/Managed/Metadata/global-metadata.dat
game="$work/game"
mkdir "$game" || fail
abi= unity= mono=
take() { # take APK: what it has of the game, which may be split in several
    unzip -Z1 "$1" > "$work/list" 2> /dev/null || return 0
    if grep -q '^assets/bin/Data/' "$work/list"; then unity=true; fi
    if grep -q '^assets/bin/Data/Managed/.*\.dll$' "$work/list"; then mono=true; fi
    for part in "$metadata" assets/bin/Data/globalgamemanagers assets/bin/Data/data.unity3d; do
        ! grep -qxF "$part" "$work/list" || unzip -qo "$1" "$part" -d "$game" || fail
    done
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
echo "$LOOKING"
take "$file"
unzip -Z1 "$file" 2> /dev/null | grep '\.apk$' > "$work/parts"
while IFS= read -r part; do
    if unzip -qop "$file" "$part" > "$work/part.apk" < /dev/null; then take "$work/part.apk"; fi
    rm -f "$work/part.apk"
done < "$work/parts"
library="$game/lib/$abi/libil2cpp.so"
if [ -z "$abi" ] || [ ! -f "$game/$metadata" ]; then
    [ -z "$mono" ] || fail "$MONO"
    [ -z "$unity" ] || fail "$PARTS"
    fail "$NO_UNITY"
fi
set -- $(od -An -tu4 -N8 "$game/$metadata")
[ "$1" = 4205910959 ] || fail "$PROTECTED"
version=$2
echo "Il2Cpp $version, $abi, $(du -h "$library" | cut -f1)"
out=$(free "${file%.*} (Il2Cpp)" "")
mkdir "$out" || fail
dumper() {
    echo "$READING (Il2CppDumper)"
    DOTNET_ROLL_FORWARD=LatestMajor DOTNET_EnableWriteXorExecute=0 \
        dotnet "$home/dumper/Il2CppDumper.dll" "$library" "$game/$metadata" "$out" < /dev/null > "$work/log" 2>&1
    [ -s "$out/dump.cs" ]
}
cpp2il() {
    if [ ! -x "$home/cpp2il" ]; then
        echo "$DOWNLOADING Cpp2IL (17 MB)"
        case $(uname -m) in
            aarch64) kind=Linux-ARM64 sum=2d8e76b11f52fd85440ec60abf87d5c3455ea54f5104e0af51da15ba4440871b ;;
            *) kind=Linux sum=526998e593c52c029c5a6215c5c6c9f9d963706bfc409fc9ff80a95c4c500349 ;;
        esac
        curl -fL -# -o "$work/cpp2il" "https://github.com/SamboyCoding/Cpp2IL/releases/download/2022.1.0-pre-release.21/Cpp2IL-2022.1.0-pre-release.21-$kind" || fail
        echo "$sum  $work/cpp2il" | sha256sum -c - > /dev/null || fail
        chmod 755 "$work/cpp2il" && mv "$work/cpp2il" "$home/cpp2il" || fail
    fi
    echo "$READING (Cpp2IL)"
    (cd "$game" && zip -q0r "$work/game.apk" .) || fail
    DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1 "$home/cpp2il" --game-path "$work/game.apk" --output-as diffable-cs \
        --output-to "$out" < /dev/null > "$work/log" 2>&1
    [ -n "$(find "$out" -name '*.cs' | head -1)" ]
}
if [ "$version" -gt 31 ] || ! dumper; then
    cpp2il || { tail -5 "$work/log" >&2; rmdir "$out" 2> /dev/null; fail "$UNSUPPORTED"; }
fi
saved "$out"
