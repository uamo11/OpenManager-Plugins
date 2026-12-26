#!/usr/bin/env bash
# Builds the engine of the Il2Cpp Dumper plugin: il2cpp-dumper-rs, by RodroidMods (GPL-3.0), as one
# program without dependencies for the machine it runs on.
#   native/il2cpp/build.sh OUT
# OUT also gets its source code, with the changes of openmanager.patch already made.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
commit=7ceec07521ba71c525e395a7fa122abcb5dc8002
mkdir -p "$1"; out=$(cd "$1" && pwd)
work=$(mktemp -d)
git init -q "$work"
git -C "$work" fetch -q --depth 1 https://github.com/rodroidmods/il2cpp-dumper-rs "$commit"
git -C "$work" checkout -q FETCH_HEAD
[ "$(git -C "$work" rev-parse HEAD)" = "$commit" ]
git -C "$work" apply "$here/openmanager.patch"
target=$(uname -m)-unknown-linux-musl
rustup target add "$target"
cd "$work"
CC=musl-gcc cargo build --release --target "$target" --bin il2cpp_dumper
cp "target/$target/release/il2cpp_dumper" "$out/il2cpp-dumper-$(uname -m)"
file "$out/il2cpp-dumper-$(uname -m)"
"$out/il2cpp-dumper-$(uname -m)" --version
rm -rf target .git
tar --sort=name --mtime=@0 --owner=0 --group=0 --numeric-owner -czf "$out/il2cpp-dumper-source.tar.gz" -C "$work" .
gzip -n9 "$out/il2cpp-dumper-$(uname -m)"
ls -l "$out"
