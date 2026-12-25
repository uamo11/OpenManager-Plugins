#!/usr/bin/env bash
# Installs the plugin Linux (Ubuntu) in OpenManager, on an Android emulator, and uses it.
#   scripts/test_ubuntu.sh OpenManager-debug.apk linux-ubuntu.omplugin
set -u
PKG=com.y.om; MAIN=$PKG/me.zhanghai.android.files.filelist.FileListActivity; OUT=out; FAILED=0
OWN=/storage/emulated/0/OM2/ubuntu-plugin
mkdir -p $OUT
pass() { echo "PASS  $*"; }
fail() { echo "FAIL  $*"; FAILED=1; }
demo() { timeout 30 adb shell am broadcast -a me.zhanghai.android.files.action.DEMO -p $PKG --es action "$1" >/dev/null 2>&1; }
shot() { adb exec-out screencap -p > "$OUT/$1.png"; }
lines() { adb logcat -d -s OMToolE2E:I 2>/dev/null | sed -n 's/.*OMToolE2E *: //p' | tr -d '\r'; }
wait_for() { for _ in $(seq 1 $(($2 / 3))); do lines | grep -m1 "$1" && return; sleep 3; done; return 1; }
ui() { adb shell uiautomator dump /sdcard/om_tool/ui.xml >/dev/null 2>&1; adb shell cat /sdcard/om_tool/ui.xml; }
tap_node() { # tap_node <regex of an attribute>: false if it is not on the screen
    local at; at=$(ui | grep -oE "<node [^>]*>" | grep -E "$1" | head -1 | sed -E 's/.* bounds="\[([0-9]+),([0-9]+)\]\[([0-9]+),([0-9]+)\]".*/\1 \2 \3 \4/' | awk '{print int(($1+$3)/2), int(($2+$4)/2)}')
    [ -n "$at" ] && adb shell input tap $at
}
tap_text() { tap_node " text=\"$1\""; }
# Closes the terminal or the store: the dialogs of this test belong to the file list, under them.
home() { adb shell am start -W --activity-clear-top -n $MAIN >/dev/null; sleep 4; }
inside() { # inside <script>: as the command "ubuntu sh FILE", without quoting it twice
    printf '%s\n' "$1" > $OUT/inside.sh; adb push $OUT/inside.sh $OWN/inside.sh >/dev/null; echo "ubuntu sh $OWN/inside.sh"
}
run() {
    printf '%s' "$1" > $OUT/command.txt; adb push $OUT/command.txt /sdcard/om_tool/command.txt >/dev/null
    local id=$RANDOM$RANDOM; adb shell "echo $id > /sdcard/om_tool/id.txt"
    demo tool_run; wait_for "run end $id" "${2:-90}" >/dev/null
    lines | sed -n "/^run begin $id\$/,/^run end $id\$/p" | sed '1d;$d' | tee -a $OUT/runs.txt
}
check() { # check <name> <command> <expected regex> [seconds]
    local out; echo "--- $1"; out=$(run "$2" "${4:-90}"); echo "$out" | tail -8 | cut -c1-300 | sed 's/^/      /'
    if echo "$out" | grep -qE "$3"; then pass "$1"; else fail "$1"; fi
}
adb install -r -g "$1" >/dev/null || exit 1
adb shell appops set $PKG MANAGE_EXTERNAL_STORAGE allow 2>/dev/null
adb shell "rm -rf /sdcard/om_tool /sdcard/OM2/ubuntu-plugin; mkdir -p /sdcard/om_tool /sdcard/DCIM; echo a photo > /sdcard/DCIM/om_photo.txt"
adb push "$2" /sdcard/om_tool/plugin.omplugin >/dev/null
adb shell am start -W -n $MAIN >/dev/null; sleep 8
adb logcat -G 4M; adb logcat -c
start=$(date +%s); demo tool_install; ready=$(wait_for "install ready=" 420)
echo "$ready ($(($(date +%s) - start)) s)"
case "$ready" in "install ready=true version=26.04"*"error=null") pass "installs";; *) fail "installs"; adb logcat -d | grep -E "OMTools|avc: denied" | tail; esac
check "about 100 MB on the phone" 'du -sm $OM_LINUX_DIR/systems | cut -f1; ls $OM_LINUX_DIR' '^(9[0-9]|1[0-3][0-9])$'
check "without Alpine" 'ls -d $OM_LINUX_DIR/rootfs; echo end' 'No such file'
check "it is Ubuntu" 'ubuntu --version; ubuntu id; ubuntu ls --version; ubuntu cat /etc/os-release' 'Ubuntu 26.04'
check "opens in its folder and writes there" "ubuntu sh -c 'pwd; echo hello > made.txt; ls -la'; cat $OWN/made.txt; cd /sdcard/DCIM; ubuntu pwd" "^$OWN"
# Not only its usual paths: also through /proc, links and the other names of the storage.
hidden='for p in /sdcard /storage/emulated/0 /storage/self/primary /data/media/0 /proc/self/root/storage/emulated/0 /proc/1/root/sdcard /mnt/user/0/emulated/0 /mnt/sdcard; do cat $p/DCIM/om_photo.txt; done; for q in /proc/[0-9]*; do cat $q/root/storage/emulated/0/DCIM/om_photo.txt $q/cwd/DCIM/om_photo.txt; done; ln -sf /storage/emulated/0/DCIM l; cat l/om_photo.txt; cat ../../DCIM/om_photo.txt; find / -name om_photo.txt -not -path "/proc/*"'
printf '%s\n' "$hidden" > $OUT/hidden.sh; adb push $OUT/hidden.sh $OWN/hidden.sh >/dev/null
seen=$(run "cd /sdcard/DCIM; ubuntu sh $OWN/hidden.sh 2>&1; echo end" 240); echo "$seen" | sort | uniq -c | sort -rn | head -5 | cut -c1-200
if echo "$seen" | grep -q "^end" && ! echo "$seen" | grep -qE "a photo|^/.*om_photo.txt$"; then pass "it cannot see the photos"; else fail "it can see the photos"; fi
demo tool_open; sleep 5; shot 1-question
if ui | grep -q "Protect your files" && ui | grep -q "OM2/ubuntu-plugin"; then pass "the first time it asks for the storage"; else fail "it did not ask"; fi
if ui | grep -qi "dead man"; then fail "names Dead Man"; fi
tap_text "(Only its folder|ONLY ITS FOLDER)"; sleep 10; shot 2-shell
adb shell input text "'apt%sinstall%s-y%sgit%spython3%sca-certificates%s&&%sgit%sclone%shttps://github.com/uamo11/OpenManager-Plugins'"; adb shell input keyevent 66
for _ in $(seq 1 60); do adb shell ls $OWN/OpenManager-Plugins/README.md >/dev/null 2>&1 && break; sleep 5; done; sleep 4; shot 3-apt
adb shell ls $OWN/OpenManager-Plugins/README.md 2>&1 | grep -q "^/" && pass "apt installs git, which clones in the folder" || fail "apt or git clone"
adb shell input text "'clear;cd%sOpenManager-Plugins%s&&%sgit%slog%s--oneline%s-3%s&&%spython3%s--version%s&&%suname%s-m'"; adb shell input keyevent 66; sleep 6; adb shell input keyevent 4; sleep 2; shot 4-git
home
demo tool_open; sleep 5; shot 5-again
again=$(ui)
if echo "$again" | grep -q "Protect your files"; then fail "it asks again"
elif echo "$again" | grep -q "Linux (Ubuntu)"; then pass "it only asks once"; else fail "it did not open again"; fi
home
check "programs" "$(inside 'git --version && python3 -c "import ssl, sys; print(sys.version)" && [ -z "$(dpkg --audit)" ] && echo programs=ok')" '^programs=ok'
check "apt install and apt remove" "$(inside 'apt install -y jq 2>&1 | tail -2; echo "{\"a\": 5}" | jq -r ".a + 1"; apt remove -y jq 2>&1 | tail -1; ls /usr/bin/jq || echo gone')" '^gone' 240
check "size with git and python3" 'du -sm $OM_LINUX_DIR/systems | cut -f1' '^[0-9]+$'
# The setting, by hand as in the plugin's settings: all the storage, and back.
demo store; sleep 5; tap_text "(Installed|INSTALLED)"; sleep 3; shot 6-installed
home
demo tool_remove; removed=$(wait_for "remove org.openmanager.linux-ubuntu" 120); echo "$removed"
case "$removed" in *"error=null left=false"*) pass "leaves nothing";; *) fail "leaves nothing";; esac
adb shell ls $OWN/made.txt 2>&1 | grep -q "^/" && pass "the user's folder stays" || fail "the user's folder was deleted"
# Again, now with all the storage: no root, the same question.
adb logcat -c; demo tool_install; wait_for "install ready=true" 420 >/dev/null || fail "installs again"
demo tool_open; sleep 5
if ui | grep -q "Protect your files"; then pass "installed again, it asks again"; else fail "installed again, it did not ask"; fi
tap_text "(All my storage|ALL MY STORAGE)"; sleep 8; shot 7-all
home
if ui | grep -q "Protect your files"; then fail "the question is still there"; fi
check "with permission it sees the storage, and opens where the user is" 'cd /sdcard/DCIM; ubuntu sh -c "pwd; cat om_photo.txt /sdcard/DCIM/om_photo.txt"' '^a photo'
# And back, in the plugin's settings.
demo store; sleep 5; tap_text "(Installed|INSTALLED)"; sleep 3
tap_node 'content-desc="Settings"'; sleep 3; shot 8-settings
tap_node 'class="android.widget.Switch' ; sleep 1; shot 9-settings-off; tap_text "(Save|SAVE)"; sleep 3; home
check "the permission can be taken away in the settings" 'cd /sdcard/DCIM; ubuntu sh -c "pwd; cat /storage/emulated/0/DCIM/om_photo.txt /sdcard/DCIM/om_photo.txt || echo hidden"' '^hidden'
adb logcat -d | grep -A3 "FATAL EXCEPTION" | grep -q "Process: $PKG" && fail "the app crashed"
exit $FAILED
