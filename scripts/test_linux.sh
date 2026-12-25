#!/usr/bin/env bash
# Installs the plugin Linux (Alpine) in a published OpenManager, on an Android emulator, and uses it.
#   scripts/test_linux.sh OpenManager-debug.apk linux-alpine.omplugin
set -u
PKG=com.y.om; MAIN=$PKG/me.zhanghai.android.files.filelist.FileListActivity; OUT=out; FAILED=0
mkdir -p $OUT
pass() { echo "PASS  $*"; }
fail() { echo "FAIL  $*"; FAILED=1; }
demo() { timeout 30 adb shell am broadcast -a me.zhanghai.android.files.action.DEMO -p $PKG --es action "$1" >/dev/null 2>&1; }
shot() { adb exec-out screencap -p > "$OUT/$1.png"; }
lines() { adb logcat -d -s OMToolE2E:I 2>/dev/null | sed -n 's/.*OMToolE2E *: //p' | tr -d '\r'; }
wait_for() { for _ in $(seq 1 $(($2 / 3))); do lines | grep -m1 "$1" && return; sleep 3; done; return 1; }
run() {
    printf '%s' "$1" > $OUT/command.txt; adb push $OUT/command.txt /sdcard/om_tool/command.txt >/dev/null
    local id=$RANDOM$RANDOM; adb shell "echo $id > /sdcard/om_tool/id.txt"
    demo tool_run; wait_for "run end $id" "${2:-90}" >/dev/null
    lines | sed -n "/^run begin $id\$/,/^run end $id\$/p" | sed '1d;$d' | tee -a $OUT/runs.txt
}
check() { # check <name> <command> <expected regex> [seconds]
    local out; echo "--- $1"; out=$(run "$2" "${4:-90}"); echo "$out" | tail -8 | sed 's/^/      /'
    if echo "$out" | grep -qE "$3"; then pass "$1"; else fail "$1"; fi
}
adb install -r -g "$1" >/dev/null || exit 1
adb shell appops set $PKG MANAGE_EXTERNAL_STORAGE allow 2>/dev/null
adb shell "rm -rf /sdcard/om_tool; mkdir -p '/sdcard/om_tool/my folder'"
adb push "$2" /sdcard/om_tool/plugin.omplugin >/dev/null
adb shell am start -W -n $MAIN >/dev/null; sleep 8
adb logcat -G 4M; adb logcat -c
ui() { adb shell uiautomator dump /sdcard/om_tool/ui.xml >/dev/null 2>&1; adb shell cat /sdcard/om_tool/ui.xml; }
demo store; sleep 5
tab=$(ui | grep -oE 'text="Store"[^>]*bounds="[^"]*"' | head -1 | sed -E 's/.*\[([0-9]+),([0-9]+)\]\[([0-9]+),([0-9]+)\]"$/\1 \2 \3 \4/' | awk '{print int(($1+$3)/2), int(($2+$4)/2)}')
adb shell input tap $tab; sleep 12; shot 0-store
if ui | grep -q 'text="Antigravity"'; then pass "the store loads"; else fail "the store loads"; fi
adb shell am start -W -n $MAIN >/dev/null; sleep 3
start=$(date +%s); demo tool_install; ready=$(wait_for "install ready=" 420)
echo "$ready ($(($(date +%s) - start)) s)"
case "$ready" in "install ready=true version=3."*"error=null") pass "installs";; *) fail "installs"; adb logcat -d | grep -E "OMTools|avc: denied" | tail; esac
check "size" 'linux sh -c "du -sm / 2>/dev/null -x | cut -f1"' '^[0-9]+$'
check "versions" 'linux --version; git --version; bash --version | head -1; ssh -V; nano --version | head -1; linux sh -c "ls --version | head -1; awk --version | head -1; sed --version | head -1"' 'GNU coreutils'
check "git clone over https in the shared storage" 'cd "/sdcard/om_tool/my folder" && git clone --depth 1 https://github.com/uamo11/OpenManager-Plugins.git repo 2>&1; c=$?; cd repo && git status --short | head -5; echo clone=$c dirty=$(git status --short | wc -l); git config --get core.filemode; git config --get core.symlinks' 'clone=0 dirty=0' 180
check "git commit, branch, diff, stash and gc" 'cd "/sdcard/om_tool/my folder/repo" && git config user.name Test && git config user.email test@example.com && git checkout -q -b try && echo x > new.txt && git add new.txt && git commit -q -m "Add a file" && echo y >> new.txt && git diff --stat && git stash -q && git stash pop -q && git commit -qam two && git gc -q; echo gc=$?; git fsck 2>&1 | tail -3; git log --oneline | head -3; echo count=$(git log --oneline | wc -l)' 'count=3' 180
check "git in the home of Linux" 'linux sh -c "cd /root && rm -rf r && git init -q r && cd r && ln -s a b && git add b && git -c user.name=T -c user.email=t@example.com commit -qm link && git ls-files -s && rm -rf /root/r"' '^120000'
adb shell "cat > '/sdcard/om_tool/my folder/it is.sh'" <<'S'
#!/bin/bash
set -euo pipefail
declare -A m=([a]=1 [b]=2)
mapfile -t l < <(printf '%s\n' "${!m[@]}" | sort)
[[ "abc" =~ ^a(.)c$ ]] && echo "re=${BASH_REMATCH[1]} keys=${l[*]} args=$# first=$1 dir=$PWD"
S
check "a bash script with a space in its name" "cd '/sdcard/om_tool/my folder' && linux bash './it is.sh' 'one two'" 're=b keys=a b args=1 first=one two dir=/s.*/my folder'
check "ssh keys" 'linux sh -c "rm -f /root/.ssh/t*; mkdir -p /root/.ssh; ssh-keygen -q -t ed25519 -N \"\" -f /root/.ssh/t && ls -l /root/.ssh && ssh-keygen -lf /root/.ssh/t.pub; ssh -o StrictHostKeyChecking=accept-new -o ConnectTimeout=15 -i /root/.ssh/t -T git@github.com; rm -f /root/.ssh/t*"' 'Permission denied \(publickey\)'
check "apk add" 'apk add -q --no-progress jq nodejs && linux sh -c "node -p 6*7; echo {} | jq -c ."' '^42' 240
check "a program that does not exist" 'apk add -q nothing-like-this; echo apk=$?' 'no such package'
demo tool_open; sleep 8; shot 1-open
adb shell input text "'git%sclone%shttps://github.com/uamo11/OpenManager-Plugins'"; adb shell input keyevent 66; sleep 25
adb shell input text "'cd%sOpenManager-Plugins%s&&%sgit%slog%s--oneline%s-4%s&&%sgit%sstatus'"; adb shell input keyevent 66; sleep 6; shot 2-git
adb shell input keyevent 4; sleep 1; shot 3-git-nokeyboard
adb shell am start -W -n $MAIN >/dev/null; sleep 3
demo tool_remove; removed=$(wait_for "remove org.openmanager.linux-alpine" 120); echo "$removed"
case "$removed" in *"error=null left=false"*) pass "leaves nothing";; *) fail "leaves nothing";; esac
adb logcat -d | grep -A3 "FATAL EXCEPTION" | grep -q "Process: $PKG" && fail "the app crashed"
exit $FAILED
