# The rain screen on Android: size, memory, start

Measured on 25 December 2026 with [`android.sh`](android.sh). **Kotlin with Android's own views is the smallest. Ours is about 43 times smaller than React
Native and 42 times smaller than Flutter**, as APK files.

## Our size on 26 December 2026

With the alarm, the time wheels and the iPad in the framework, the same screen is an APK of 385,530 bytes, 364,875 bytes unpacked and 201,556 bytes after `gzip -9`.
Memory and start were not measured again. The table below is from the day before.

## Newer numbers: Blood 0.0.23, a quiet machine

Measured later the same day with `android.sh run`, on the present build of ours and the same builds of the others. The README uses these. The load stayed
below 7 on 16 cores. The emulator is Android 15, x86_64, with 6 cores.

| | Bone Native | React Native, unpacked copy | Flutter | Kotlin |
|---|---|---|---|---|
| APK file, bytes | 348,585 | 15,033,407 (the real APK) | 14,521,640 | **34,039** |
| Installed, bytes | 327,109 | 16,259,475 | 14,875,278 | **67,000** |
| `gzip -9` of the APK, bytes | 185,804 | 6,200,849 (the real APK) | 6,788,644 | **23,394** |
| Memory, middle of 5 (range) | 30.4 MB (29.8 to 30.6) | 88.2 MB (87.4 to 88.4) | 136.5 MB (135.6 to 136.8) | **24.8 MB** (24.6 to 25.0) |
| Cold start, middle of 10 (range) | **0.56 s** (0.53 to 0.82) | 0.81 s (0.68 to 1.00) | 1.82 s (1.65 to 2.61) | 0.92 s (0.79 to 1.13) |

The notes further down on translated code, on React Native's copy and on what `TotalTime` means apply here too. Everything below is the first measurement,
with Blood 0.0.22 on a busy machine.

## Size

arm64-v8a only, release builds, the same debug key and signing command, no launcher icon. Exact bytes.

| | Bone Native | React Native | Flutter | Kotlin |
|---|---|---|---|---|
| APK file | 311,721 | 15,033,407 | 14,521,640 | **34,039** |
| Installed: everything in the APK, unpacked | 292,837 | 16,259,475 | 14,875,278 | **67,000** |
| of that, machine code (.so) | 288,384 | 12,308,888 | 14,100,104 | 0 |
| `gzip -9` of the APK, close to the download | 165,146 | 6,200,849 | 6,788,644 | **23,394** |

- **Ours includes live rain sound.** The other three are silent.
- **Why Kotlin wins:** its views and the runtime for its code are already in Android. It is the counterpart of SwiftUI on the iPhone. 57 kB of its 67 kB are
  description files of the Kotlin library and the like, which a normal build leaves in.
- **Checked:** the only machine code in ours, React Native and Flutter is arm64-v8a, Kotlin has none. All carry the same certificate. All four screens were
  looked at once on the still picture; nobody tapped through them.
- **Our APK is larger than its contents** because Android wants machine code at 16 KB steps.
- **Packing matters for the APK row:** all three store machine code uncompressed, as is usual today. React Native with compressed libraries is a 7,050,303 byte
  file, but then the phone keeps the unpacked ones beside it. The other two rows do not depend on this.
- Android also keeps compiled code on the phone after installing. That is not counted. No number here comes from Google Play.

| | Versions | Settings |
|---|---|---|
| Bone Native | Blood 0.0.22 | `tools/android.sh examples/rain`: `--release --opt=z --lto=full` |
| React Native | 0.89.1, Android plugin 9.2.1, Node 26.15.1 | new project; Hermes (default), R8 on (`enableProguardInReleaseBuilds`), one processor type, as its guide says |
| Flutter | 3.50.4, Dart 3.14.4, Android plugin 9.3.1 | new project; `--release --split-per-abi --target-platform android-arm64 --split-debug-info`, R8 is its default |
| Kotlin | Android plugin 9.3.1, Gradle 9.9.4 | R8 and resource shrinking, no libraries |

- React Native: `react-native-safe-area-context` and `new-app-screen` from the new project were removed, because the screen does not use them. That makes it smaller.
- Flutter without `--split-debug-info`: APK 14,914,856, installed 15,268,494, gzip 7,023,566. Its size guide advises the flag, so the smaller one is in the table.
- Lowest Android: 9 for ours and Kotlin, 7 for React Native and Flutter, as their new projects have it.
- The screens are alike, not equal: React Native's slider is written in JavaScript, ours, Flutter's and Kotlin's are the ready-made ones. React Native draws no
  shadow, because the code uses the iPhone names for it.

## Memory and start, in an emulator

Android 15 (Google APIs, x86_64), Pixel 7 screen, 4 cores, 3 GB, software graphics, on a shared 16 core Ubuntu machine. Memory 10 s after start on the still
screen, start with `am start -W` after `force-stop`. The apps took turns and each round began with another one. A round before the first is not counted.

| | Bone Native | React Native | Flutter | Kotlin |
|---|---|---|---|---|
| Memory, middle of 5 (range) | 34.5 MB (34.2 to 34.7) | - | 141.5 MB (140.6 to 141.8) | **29.5 MB** (29.4 to 29.6) |
| Cold start, first pass, middle of 10 (range) | 2.17 s (1.74 to 3.07) | - | 10.1 s (6.80 to over 10, 3 of 10 timed out) | 2.74 s (2.20 to 3.52) |
| Cold start, second pass, middle of 7 (range) | 2.15 s (1.41 to 2.89) | - | 8.02 s (5.30 to over 10, 2 of 7 timed out) | 2.56 s (2.22 to 3.03) |

MB here are 1,000 kB as `dumpsys meminfo` gives them (TOTAL PSS).

**React Native is empty because its real APK does not run there.** On a phone that lists x86_64 first, it looks for its libraries in `lib/x86_64` of the APK
and stops. A copy with the same code, whose libraries Android unpacks while installing, does run: 93.3 MB (93.1 to 93.5), start 3.54 s (2.71 to 4.11) and
2.72 s (1.79 to 3.80). That is a hint, not a measurement of the app whose size is in the table.

- **These numbers say little about a real phone.** The emulator is x86_64. Ours, React Native and Flutter are arm64 only, so their machine code was
  translated, which slows them and adds memory. Kotlin has no machine code of its own, nothing of it was translated: that favours it.
- **Start is inconclusive.** Other emulators were using the machine (load 28 to 45 on 16 cores). Only Flutter is clearly apart from the rest, and why was not
  looked into. Ours and Kotlin overlap. `TotalTime` ends at the first window drawn, which in React Native can come before the content.
- Memory hardly moved between runs and passes, so the order is solid for this emulator. Graphics memory reads 0 for our app there, a phone may count more.

- The second pass was a repeat, hoping for a quieter machine. It did not get quieter. From its round 8 on another check of ours ran in the same emulator, so rounds
  8 to 10 are not in the table; they are below. Its memory: ours 34.4, Flutter 142.0, Kotlin 29.5 MB, the React Native copy 93.6 MB.
- A start that timed out counts as slower than the middle one. `am` gives up after about 10 s; the app did open later.

## Raw

Sizes:

```
size bone apk 311721 installed 292837 zipped 165146 abis arm64-v8a rest=4453 so=288384
size flutter-plain apk 14914856 installed 15268494 zipped 7023566 abis arm64-v8a assets=165829 dex=524788 rest=84557 so=14493320
size flutter apk 14521640 installed 14875278 zipped 6788644 abis arm64-v8a assets=165829 dex=524788 rest=84557 so=14100104
size kotlin apk 34039 installed 67000 zipped 23394 abis none dex=9660 rest=57340
size react-native-unpacked apk 7050303 installed 16259475 zipped 6190468 abis arm64-v8a assets=928638 dex=2209684 rest=812265 so=12308888
size react-native apk 15033407 installed 16259475 zipped 6200849 abis arm64-v8a assets=928638 dex=2209684 rest=812265 so=12308888
```

First pass (start in ms, `react-native` is the unpacked copy):

```
 08:12:17 up  2:10,  0 users,  load average: 29.22, 24.80, 18.16
device google/sdk_gphone64_x86_64/emu64xa:15/AE3A.240806.043/12960925:userdebug/dev-keys abis x86_64,arm64-v8a cores 4
react native runs from react-native-unpacked.apk
installed bone primaryCpuAbi=arm64-v8a
installed react-native primaryCpuAbi=arm64-v8a
installed flutter primaryCpuAbi=arm64-v8a
installed kotlin primaryCpuAbi=arm64-v8a
run 0 bone start ok COLD 2848 pss_kb - alive 1 load 32.82
run 0 react-native start ok COLD 3322 pss_kb - alive 1 load 31.75
run 0 flutter start ok COLD 6212 pss_kb - alive 1 load 31.64
run 0 kotlin start ok COLD 2570 pss_kb - alive 1 load 30.16
run 1 react-native start ok COLD 2706 pss_kb 93088 alive 1 load 31.34
run 1 flutter start ok COLD 6795 pss_kb 141488 alive 1 load 30.45
run 1 kotlin start ok COLD 2341 pss_kb 29461 alive 1 load 29.82
run 1 bone start ok COLD 1736 pss_kb 34517 alive 1 load 29.37
run 2 flutter start ok COLD 7640 pss_kb 141456 alive 1 load 28.21
run 2 kotlin start ok COLD 2199 pss_kb 29506 alive 1 load 28.06
run 2 bone start ok COLD 1833 pss_kb 34165 alive 1 load 28.35
run 2 react-native start ok COLD 3461 pss_kb 93279 alive 1 load 29.53
run 3 kotlin start ok COLD 2673 pss_kb 29589 alive 1 load 29.92
run 3 bone start ok COLD 1898 pss_kb 34440 alive 1 load 30.09
run 3 react-native start ok COLD 3127 pss_kb 93486 alive 1 load 31.37
run 3 flutter start ok COLD 8895 pss_kb 140553 alive 1 load 32.20
run 4 bone start ok COLD 2148 pss_kb 34584 alive 1 load 32.92
run 4 react-native start ok COLD 3624 pss_kb 93537 alive 1 load 33.61
run 4 flutter start ok COLD 10079 pss_kb 141762 alive 1 load 36.72
run 4 kotlin start ok COLD 2721 pss_kb 29440 alive 1 load 38.15
run 5 react-native start ok COLD 3598 pss_kb 93343 alive 1 load 39.97
run 5 flutter start ok COLD 9852 pss_kb 141796 alive 1 load 40.06
run 5 kotlin start ok COLD 2491 pss_kb 29577 alive 1 load 43.78
run 5 bone start ok COLD 2428 pss_kb 34672 alive 1 load 43.81
run 6 flutter start ok COLD 10125 pss_kb - alive 1 load 44.58
run 6 kotlin start ok COLD 2767 pss_kb - alive 1 load 43.30
run 6 bone start ok COLD 2184 pss_kb - alive 1 load 43.63
run 6 react-native start ok COLD 3271 pss_kb - alive 1 load 44.06
run 7 kotlin start ok COLD 2769 pss_kb - alive 1 load 44.48
run 7 bone start ok COLD 2000 pss_kb - alive 1 load 42.98
run 7 react-native start ok COLD 3474 pss_kb - alive 1 load 43.70
run 7 flutter start timeout UNKNOWN pss_kb - alive 1 load 42.74
run 8 bone start ok COLD 2932 pss_kb - alive 1 load 41.54
run 8 react-native start ok COLD 3856 pss_kb - alive 1 load 43.23
run 8 flutter start timeout UNKNOWN pss_kb - alive 1 load 41.76
run 8 kotlin start ok COLD 2952 pss_kb - alive 1 load 40.71
run 9 react-native start ok COLD 3766 pss_kb - alive 1 load 41.16
run 9 flutter start timeout UNKNOWN pss_kb - alive 1 load 42.03
run 9 kotlin start ok COLD 3518 pss_kb - alive 1 load 41.22
run 9 bone start ok COLD 2411 pss_kb - alive 1 load 42.08
run 10 flutter start ok COLD 10552 pss_kb - alive 1 load 42.88
run 10 kotlin start ok COLD 3266 pss_kb - alive 1 load 42.47
run 10 bone start ok COLD 3070 pss_kb - alive 1 load 42.03
run 10 react-native start ok COLD 4110 pss_kb - alive 1 load 43.05
 08:23:12 up  2:21,  0 users,  load average: 42.01, 38.34, 28.38
```

Second pass:

```
waited 600 s
 08:33:28 up  2:31,  0 users,  load average: 31.53, 35.06, 31.80
device google/sdk_gphone64_x86_64/emu64xa:15/AE3A.240806.043/12960925:userdebug/dev-keys abis x86_64,arm64-v8a cores 4
react native runs from react-native-unpacked.apk
installed bone primaryCpuAbi=arm64-v8a
installed react-native primaryCpuAbi=arm64-v8a
installed flutter primaryCpuAbi=arm64-v8a
installed kotlin primaryCpuAbi=arm64-v8a
run 0 bone start ok COLD 2062 pss_kb - alive 1 load 32.49
run 0 react-native start ok COLD 2909 pss_kb - alive 1 load 34.49
run 0 flutter start ok COLD 10242 pss_kb - alive 1 load 35.21
run 0 kotlin start ok COLD 2727 pss_kb - alive 1 load 34.49
run 1 react-native start ok COLD 3800 pss_kb 93592 alive 1 load 36.00
run 1 flutter start timeout UNKNOWN pss_kb 141676 alive 1 load 37.85
run 1 kotlin start ok COLD 3026 pss_kb 29338 alive 1 load 37.75
run 1 bone start ok COLD 2801 pss_kb 34918 alive 1 load 39.68
run 2 flutter start timeout UNKNOWN pss_kb 142356 alive 1 load 40.69
run 2 kotlin start ok COLD 2587 pss_kb 29485 alive 1 load 39.26
run 2 bone start ok COLD 2891 pss_kb 34305 alive 1 load 39.60
run 2 react-native start ok COLD 3720 pss_kb 93704 alive 1 load 38.91
run 3 kotlin start ok COLD 2549 pss_kb 29611 alive 1 load 37.71
run 3 bone start ok COLD 1977 pss_kb 34398 alive 1 load 37.65
run 3 react-native start ok COLD 3533 pss_kb 93551 alive 1 load 39.26
run 3 flutter start ok COLD 8021 pss_kb 142132 alive 1 load 41.02
run 4 bone start ok COLD 2632 pss_kb 34339 alive 1 load 43.16
run 4 react-native start ok COLD 2719 pss_kb 93529 alive 1 load 42.04
run 4 flutter start ok COLD 10984 pss_kb 142035 alive 1 load 41.10
run 4 kotlin start ok COLD 2797 pss_kb 29878 alive 1 load 39.73
run 5 react-native start ok COLD 2308 pss_kb 93353 alive 1 load 39.35
run 5 flutter start ok COLD 7323 pss_kb 141412 alive 1 load 39.14
run 5 kotlin start ok COLD 2495 pss_kb 29091 alive 1 load 38.88
run 5 bone start ok COLD 2154 pss_kb 34660 alive 1 load 37.63
run 6 flutter start ok COLD 7677 pss_kb - alive 1 load 36.79
run 6 kotlin start ok COLD 2221 pss_kb - alive 1 load 34.34
run 6 bone start ok COLD 1411 pss_kb - alive 1 load 33.43
run 6 react-native start ok COLD 2258 pss_kb - alive 1 load 33.64
run 7 kotlin start ok COLD 2560 pss_kb - alive 1 load 32.87
run 7 bone start ok COLD 1468 pss_kb - alive 1 load 32.72
run 7 react-native start ok COLD 1794 pss_kb - alive 1 load 33.79
run 7 flutter start ok COLD 5304 pss_kb - alive 1 load 32.61
run 8 bone start ok COLD 2149 pss_kb - alive 1 load 31.30
run 8 react-native start ok COLD 2555 pss_kb - alive 1 load 31.12
run 8 flutter start ok COLD 5660 pss_kb - alive 1 load 29.74
run 8 kotlin start ok COLD 2392 pss_kb - alive 1 load 29.47
run 9 react-native start ok COLD 2994 pss_kb - alive 1 load 29.91
run 9 flutter start ok COLD 8383 pss_kb - alive 1 load 30.86
run 9 kotlin start ok COLD 2707 pss_kb - alive 1 load 32.10
run 9 bone start ok COLD 2092 pss_kb - alive 1 load 33.15
run 10 flutter start ok COLD 8829 pss_kb - alive 1 load 34.90
run 10 kotlin start ok COLD 2387 pss_kb - alive 1 load 36.28
run 10 bone start ok COLD 1961 pss_kb - alive 1 load 36.80
run 10 react-native start ok COLD 3018 pss_kb - alive 1 load 36.18
 08:43:56 up  2:42,  0 users,  load average: 36.32, 36.24, 34.43
```
