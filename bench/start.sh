#!/bin/bash
# Seconds from the start of an app to its first picture, as iOS itself logs them, with the apps in turns.
# start.sh SIMULATOR ROUNDS ID...   The first round only fills the caches.
U=$1; rounds=$2; shift 2; ids=("$@"); n=${#ids[@]}
from=$(date '+%Y-%m-%d %H:%M:%S')
for r in $(seq 0 $rounds); do
  [ $r = 1 ] && from=$(date '+%Y-%m-%d %H:%M:%S')
  for k in $(seq 0 $((n - 1))); do id=${ids[$(((k + r) % n))]}
    xcrun simctl launch $U $id >/dev/null; sleep 4; xcrun simctl terminate $U $id; sleep 1
  done
done
xcrun simctl spawn $U log show --start "$from" --signpost --style ndjson --predicate 'subsystem == "com.apple.app_launch_measurement"'
