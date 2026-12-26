#!/usr/bin/env bash
# How much processor time one update takes on a phone, before a change of the framework and after it:
#   bench/pace/phone.sh iphone ../before .        two folders with Bone Native, and a simulator or an emulator that runs
# The same app (bench/pace/app) is built with both. They run in turns, so that a busy machine slows both down.
# Three screens: 30 rows and 300 rows where a word and two colours change, and 30 rows where one row only moves.
set -euo pipefail
kind=$1; before=$(cd "$2" && pwd); after=$(cd "$3" && pwd); rounds=${4:-3}
here=$(cd "$(dirname "$0")" && pwd); id=app.tuandev.bonepace
out=$after/build/pace-phone; rm -rf "$out"; mkdir -p "$out"
cases="30:false 300:false 30:true"

for which in before after; do
  root=${!which}
  for case in $cases; do
    rows=${case%:*}; slides=${case#*:}; app=$root/bench/pace/v
    rm -rf "$app"; mkdir -p "$root/bench/pace"; cp -r "$here/app" "$app"
    sed -i.old "s/rows: u64 = 100/rows: u64 = $rows/; s/slides: bool = false/slides: bool = $slides/" "$app/app.blood"; rm "$app/app.blood.old"
    if [ "$kind" = iphone ]; then
      (cd "$root" && bash tools/iphone.sh sim bench/pace/v) > "$out/build.txt" 2>&1 || { cat "$out/build.txt"; exit 1; }
      cp -R "$root/build/sim/Pace.app" "$out/$which-$rows-$slides.app"
    else
      (cd "$root" && bash tools/android.sh bench/pace/v) > "$out/build.txt" 2>&1 || { cat "$out/build.txt"; exit 1; }
      cp "$root/build/android/V.apk" "$out/$which-$rows-$slides.apk"
    fi
    rm -rf "$app"
  done
done

seconds() { python3 -c 'import sys; print(sum(float(x) * 60 ** i for i, x in enumerate(reversed(sys.argv[1].split(":")))))' "$1"; }
spent() {  # of the app alone, in ms
  if [ "$kind" = iphone ]; then python3 -c "print($(seconds "$(ps -o time= -p "$pid" | tr -d ' ')") * 1000)"
  else adb shell "cat /proc/$pid/stat" | awk '{print ($14 + $15) * 10}'; fi
}

lost() {  # the app did not start on Android: say why
  echo "$1 did not start"; cat "$out/start.txt"; adb shell getprop ro.product.cpu.abilist
  adb logcat -d -t 3000 | grep -E "$id|bone|AndroidRuntime|DEBUG  |linker|nativebridge|ndk_translation| F " | tail -80; exit 1
}

for round in $(seq "$rounds"); do
  for case in $cases; do
    for which in $([ $((round % 2)) = 1 ] && echo before after || echo after before); do
      name=$which-${case%:*}-${case#*:}
      if [ "$kind" = iphone ]; then
        xcrun simctl uninstall booted $id 2>/dev/null || true
        xcrun simctl install booted "$out/$name.app"
        pid=$(xcrun simctl launch booted $id | awk '{print $2}')
      else
        adb uninstall $id > /dev/null 2>&1 || true
        adb logcat -c || true
        adb install "$out/$name.apk" > "$out/start.txt" 2>&1 || lost "$name"
        # Its first page has another name in older versions.
        page=$(adb shell cmd package resolve-activity --brief -c android.intent.category.LAUNCHER $id | tr -d '' | tail -1)
        adb shell am start -W -n "'$page'" >> "$out/start.txt" 2>&1 || lost "$name"
        pid=; for _ in 1 2 3 4 5; do pid=$(adb shell pidof $id | tr -d '\r' || true); [ -n "$pid" ] && break; sleep 1; done
        [ -n "$pid" ] || lost "$name"
      fi
      sleep 6
      [ "$kind" = iphone ] || adb shell dumpsys gfxinfo $id reset > /dev/null
      a=$(spent); sleep "$([ "$kind" = iphone ] && echo 26 || echo 40)"; b=$(spent)
      frames=
      if [ "$kind" = iphone ]; then
        xcrun simctl io booted screenshot "$out/$name.png" > /dev/null 2>&1
      else
        adb exec-out screencap -p > "$out/$name.png"
        frames=$(adb shell dumpsys gfxinfo $id | tr -d '\r' | awk -F': ' '/^Total frames|^Janky frames:|^50th perc|^90th perc|^95th perc|^99th perc/ {printf " | %s %s", $1, $2}')
        # Did all updates come, and does the phone show the last words?
        if [ "${case#*:}" = false ]; then
          adb shell uiautomator dump /sdcard/pace.xml > /dev/null 2>&1 || true
          adb shell cat /sdcard/pace.xml | grep -q 'Mark 7"' && frames="$frames | ends right" || frames="$frames | DOES NOT END AT MARK 7"
        fi
      fi
      echo "$which|$case|$(python3 -c "print(round(($b - $a) / 600, 3))")$frames" | tee -a "$out/results.txt"
    done
  done
done
[ "$kind" = iphone ] || adb logcat -d -b crash -t 40 > "$out/crash.txt"

python3 - "$out/results.txt" <<'P'
import collections, statistics, sys
found = collections.defaultdict(list)
for line in open(sys.argv[1]):
    which, case, ms = line.split("|")[:3]
    found[case, which].append(float(ms))
print("\n| Screen | before, ms per update | after | change |\n|---|---|---|---|")
for case in dict.fromkeys(case for case, _ in found):
    rows, slides = case.split(":")
    a, b = (found[case, w] for w in ("before", "after"))
    x, y = statistics.median(a), statistics.median(b)
    show = lambda v: f"{statistics.median(v):.2f} ({min(v):.2f} to {max(v):.2f})"
    print(f"| {rows} rows, {'one moves' if slides == 'true' else 'words and colours change'} | {show(a)} | {show(b)} | {(y / x - 1) * 100:+.0f}% |" if x else f"| {case} | {show(a)} | {show(b)} | |")
P
