#!/bin/bash
# On a Mac with everything built: sizes of the iPhone apps, then memory and processor time in the simulator, in turns.
# measure.sh SIMULATOR ROUNDS SWIFT.app BONE.app FLUTTER.app REACT.app   (the four iPhone builds)
U=$1; rounds=$2; shift 2
for a in "$@"; do
  t=$(mktemp -d); mkdir $t/Payload; cp -R "$a" $t/Payload/
  # A store build has no debug names left in it, a plain Xcode build does.
  find $t/Payload -type f | while read f; do file -b "$f" | grep -q Mach-O && strip -rSTx "$f" 2>/dev/null; done
  (cd $t; zip -qr9 a.ipa Payload)
  echo "size $(basename "$(dirname "$a")")/$(basename "$a") $(find $t/Payload -type f -exec stat -f %z {} + | awk '{s+=$1} END {print s}') zipped $(stat -f %z $t/a.ipa)"
done
[ $rounds = 0 ] && exit
for r in $(seq $rounds); do for id in app.tuandev.bonerain org.reactjs.native.example.RnSame app.tuandev.swiftrain; do
  xcrun simctl terminate $U $id 2>/dev/null; sleep 1
  pid=$(xcrun simctl launch $U $id | awk '{print $2}'); sleep 8
  echo "run $r $id memory $(footprint -p $pid 2>/dev/null | grep -m1 -oE 'Footprint: [0-9.]+ [KMG]B') cpu $(ps -o time= -p $pid)"
  [ $r = 1 ] && xcrun simctl io $U screenshot shot-$id.png >/dev/null 2>&1
  xcrun simctl terminate $U $id
done; done
