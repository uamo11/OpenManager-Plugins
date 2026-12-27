#!/usr/bin/env bash
# In an emulator: what each Android shows, and that an app of our choice is seen doing known things.
set -u; fail=0
ok() { echo "OK $1"; }; bad() { echo "FAIL $1"; fail=1; }
adb root > /dev/null; adb wait-for-device; sleep 3
adb push out/x86_64/om-kernel /data/local/tmp/om-kernel > /dev/null; adb shell chmod 755 /data/local/tmp/om-kernel
echo "ANDROID $(adb shell getprop ro.build.version.release)"
adb shell /data/local/tmp/om-kernel check | tee check.json
python3 - <<'P' || fail=1
import json
r=json.load(open('check.json')); s=r.get('can_see',{})
for k,v in s.items(): print('SEE' if v['seen'] else 'FAIL see',k,'with',v['with'],'tried',v['tried'])
raise SystemExit(0 if s and all(v['seen'] for v in s.values()) else 1)
P
# A known run, by an app's user, next to the noise of the rest of the phone.
adb shell '/data/local/tmp/om-kernel watch --uid 10999 --seconds 9 > /data/local/tmp/w.json 2>&1' & w=$!
sleep 6
adb shell 'su 10999 sh -c "cat /data/local/tmp/om-no-such; mkdir /data/local/tmp/om-dir; service check window; i=0; while [ \$i -lt 200 ]; do read x < /proc/version; i=\$((i+1)); done"' > /dev/null 2>&1
adb shell 'cat /data/local/tmp/om-from-root' > /dev/null 2>&1
wait $w; adb pull /data/local/tmp/w.json . > /dev/null
python3 - <<'P' || fail=1
import json
v=[json.loads(l) for l in open('w.json')]; bad=0
def t(n,c):
    global bad; print('OK' if c else 'FAIL',n); bad|=not c
t('every line is JSON', len(v)>5)
t('missing file seen', any(e['kind']=='open' and e['path']=='/data/local/tmp/om-no-such' for e in v))
t('folder seen', any(e['kind']=='create_folder' and e['path']=='/data/local/tmp/om-dir' for e in v))
n=sum(e['kind']=='open' and e['path']=='/proc/version' for e in v); print('  /proc/version opened', n); t('200 of 200 opens', n==200)
t('service seen in Binder', any(e['kind']=='binder' and e['interface']=='android.os.IServiceManager' for e in v))
t('nobody else seen', all(e.get('uid',10999)==10999 for e in v))
t('nothing lost', not any(e['kind']=='lost' for e in v))
raise SystemExit(bad)
P
# A whole app, opening for the first time.
u=$(adb shell pm list packages -U com.android.settings | tr -d '\r' | sed -n 's/^package:com.android.settings uid://p')
adb shell "/data/local/tmp/om-kernel watch --uid $u --seconds 14 > /data/local/tmp/a.json 2>&1" & w=$!
sleep 5; adb shell am force-stop com.android.settings; adb shell am start -W -a android.settings.SETTINGS > /dev/null 2>&1; wait $w; adb pull /data/local/tmp/a.json . > /dev/null
python3 -c "
import json,collections
v=[json.loads(l) for l in open('a.json')]; print('SETTINGS uid $u', dict(collections.Counter(e['kind'] for e in v)), 'lost', sum(e['count'] for e in v if e['kind']=='lost'))
for e in [e for e in v if e['kind']=='binder'][:8]: print('  ', e['interface'], e['code'], 'x', e['count'])"
# Stopped half way: it still tells its summary.
adb shell '/data/local/tmp/om-kernel watch --uid 1000 > /data/local/tmp/s.json & p=$!; sleep 9; kill $p; wait $p; tail -1 /data/local/tmp/s.json; rm /data/local/tmp/s.json' | grep -q '"kind":"binder"' && ok "stopped with its summary" || bad "no summary when stopped"
# Nothing stays in the kernel afterwards.
left=$(adb shell "cat /sys/kernel/tracing/kprobe_events 2>/dev/null || cat /sys/kernel/debug/tracing/kprobe_events" | grep -c aya); [ "$left" = 0 ] && ok "no probe left" || bad "probes left: $left"
adb shell 'rm -rf /data/local/tmp/om-kernel /data/local/tmp/w.json /data/local/tmp/a.json /data/local/tmp/om-dir'
[ $fail = 0 ] && echo "RESULT all passed" || echo "RESULT failed"; exit $fail
