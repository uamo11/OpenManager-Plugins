#!/usr/bin/env bash
# build.sh OUT ABI...: om-kernel for Android. Needs clang with the bpf target, cargo and the NDK.
set -euo pipefail
out=$(realpath -m "$1"); shift
cd "$(dirname "$0")"
bin=$(ls -d "${ANDROID_NDK_HOME:-$(ls -d "$ANDROID_HOME"/ndk/* | sort -V | tail -1)}"/toolchains/llvm/prebuilt/*/bin)
for abi; do
  case $abi in
    arm64-v8a) triple=aarch64-linux-android; cpu=ARM64 ;;
    x86_64) triple=x86_64-linux-android; cpu=X86 ;;
    *) echo "no $abi" >&2; exit 1 ;;
  esac
  mkdir -p "$out/$abi"
  # v1 of the instructions: kernels 4.14 know no other.
  clang -O2 -Wall -Werror -target bpf -mcpu=v1 -D$cpu -c bpf/om.bpf.c -o "$out/$abi/om.bpf.o"
  rustup target add $triple > /dev/null 2>&1 || true
  export OM_BPF="$out/$abi/om.bpf.o"
  env "CARGO_TARGET_$(echo $triple | tr a-z- A-Z_)_LINKER=$bin/${triple}26-clang" cargo build --release --locked --target $triple
  cp "$(find target -path "*$triple*" -path '*release*' -name om-kernel -type f -perm -u+x | head -1)" "$out/$abi/om-kernel"
  # The parts that belong together (code and its map) must agree on 16 KB pages too.
  ls -l "$out/$abi"; gzip -9c "$out/$abi/om-kernel" | wc -c
done
