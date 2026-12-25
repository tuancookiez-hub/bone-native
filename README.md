<h1 align="center">
<picture>
  <source media="(prefers-reduced-motion: reduce) and (max-width: 640px)" srcset="docs/assets/banner-mobile.png">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/assets/banner.png">
  <source media="(max-width: 640px)" srcset="docs/assets/banner-mobile.webp">
  <img src="docs/assets/banner.webp" width="100%" alt="Bone Native. iPhone and Android apps, Blood to the bone, nothing in between. The name is built from bones, with a skull for the O. Beside it, bones fall into an iPhone and an Android phone and become the same screen on both: a title, a button, a slider.">
</picture>
</h1>

**Bone Native makes iPhone and Android apps in the [Blood](https://blood-lang.org) language.** You describe the screen once, and it keeps the phone's own
views in step with it. There is no Swift, Java, Kotlin or JavaScript file, neither in your app nor in the framework.

Early work. Its first full app, [Dozewave](#a-whole-app), runs on a real iPhone through TestFlight. On Android it has only [run in the emulator](#limits) so far.
An independent project, not affiliated with the Blood team.

[An app](#an-app) · [A whole app](#a-whole-app) · [What works](#what-works) · [Not yet](#not-yet) · [Size and speed](#size-and-speed) · [Build it](#build-it) · [Examples](#examples) · [How it works](#how-it-works) · [Limits](#limits) · [Credits](#credits)

## An app

<img src="docs/assets/rain.png" align="right" width="240" alt="The rain app in the iPhone simulator: the word Rain, 'a storm' below it, a round Pause button in a glowing ring, a slider at its right end, and a sleep timer set to 30 minutes.">

An app is a state, the messages that change it, and a function that draws it. This is a counter, from [`examples/hello`](examples/hello/app.blood):

```blood
@derive(Copy)
pub struct State { count: u32 = 0 }

@derive(Copy, Eq)
pub enum Msg { Add }

/// What a message changes.
pub fn on(mut s: State, move msg: Msg, mut cmds: bone.Cmds<Msg>) {
    match move msg {
        .Add => {
            s.count += 1
            cmds.haptic(.Light)
        }
    }
}

/// What the screen looks like now.
pub fn draw(s: State, mut v: bone.View<Msg>) {
    let ink = if v.env.dark { bone.WHITE } else { bone.BLACK }
    let paper = if v.env.dark { bone.BLACK } else { bone.WHITE }
    let page = bone.Style {
        flex: 1.0, gap: 24.0, background: paper
        align: .Center, justify: .Center
    }
    let big = bone.Style { font_size: 72.0, weight: .Bold, color: ink }
    let red = bone.Style {
        padding: 16.0, radius: 14.0
        background: bone.rgb(0xDC1F3A), color: bone.WHITE
    }
    v.col("page", page) { mut v =>
        v.text("count", "${s.count}", big)
        v.button("add", "One more", .Add, red)
    }
}
```

After each message `draw` runs again, and only what changed reaches the screen. The same file becomes both apps.

Apps can be tested without a phone:

```blood
test "a tap counts" {
    let t = bone.Test.open<State, Msg>(State {}, draw, on)
    t.tap("page/add")
    t.tap("page/add")
    assert t.text("page/count") == "2"
}
```

## A whole app

<img src="docs/assets/sleep.png" align="right" width="240" alt="Dozewave in the iPhone simulator. Rain and Fire are lit among eight round sound buttons. Below them each has a slider, then a link to save the mix, and at the bottom the sleep timer and a pause button.">

**Dozewave** plays sounds to fall asleep to: rain, thunder, ocean, wind, fire, a summer night, a fan and plain noise.

- **Mix them.** Every sound has its own slider, from drizzle to storm or from embers to a big fire. Six mixes are ready, and you can save your own.
- **A sleep timer** fades the sound out over its last 30 seconds.
- **There is not one recording in it.** The phone calculates every sound while you listen, so nothing repeats.
- **No account, no ads, no internet.**

It is **0.48 MB on the iPhone and 0.40 MB on Android**, icon included. That is 1,394 lines of Blood on a framework of 10,929, comments and tests counted.
The code is in [`examples/sleep`](examples/sleep/app.blood).

<br clear="right">

## What works

<picture>
  <source media="(prefers-reduced-motion: reduce) and (max-width: 640px)" srcset="docs/assets/features-mobile.png">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/assets/features.png">
  <source media="(max-width: 640px)" srcset="docs/assets/features-mobile.webp">
  <img src="docs/assets/features.webp" width="100%" alt="Six moving samples made of bones. A name is typed on a bone keyboard. A request goes out and a picture of a skull comes back. A long list scrolls past row 500. A page slides in from the side and a sheet from below. A switch turns on and a skull springs larger, with a slider below. A sound wave made of ribs.">
</picture>

Seen in the iPhone simulator and in the Android emulator; the real iPhone has only run Dozewave. "Add-on" means React Native needs a separate package for it.

| | Bone Native | React Native |
|---|---|---|
| Text, buttons, flexbox, light and dark | yes | yes |
| Switch, spinner, text fields with the keyboard | yes | yes |
| Slider | yes | add-on |
| Pictures from the internet, `fetch` | yes | yes |
| Scrolling pages, sideways strips | yes | yes |
| Lists of 1,000 rows | yes, rows of one height | yes |
| Springs and timers | yes | yes |
| Pages with a header and back, sheets | yes | add-on |
| Questions (alerts), share sheet, links | yes | yes |
| Clipboard, saved data | yes | add-on |
| Haptics | yes, but not yet checked on a phone | add-on |
| Sound that the app calculates live | yes, heard on a real iPhone | add-on |
| SVG drawings | yes | add-on |
| Text with mixed styles, own fonts | yes | yes |
| Pull to refresh, rotation, the phone's text size | yes | yes |
| Swiping back from the edge on iPhone, the back gesture on Android | yes | add-on |
| Screen reader: names, roles and pressing | yes, but never tried with VoiceOver or TalkBack | yes |
| Screen reader: whether your own switch is on, long press | not yet | yes |
| Seeing a change without a new build | not yet | yes |
| Released apps in the stores | not yet | yes |

## Not yet

- Everything marked "not yet" above.
- Camera, maps, location, notifications, video, WebSockets and purchases. React Native has packages for these. Here you would add the calls yourself, in Blood.
- Lists whose rows have different heights.
- iPad, web and desktop.

If you need any of this today, take React Native.

## Size and speed

### iPhone

<picture>
  <source media="(max-width: 640px)" srcset="docs/assets/size-mobile.png">
  <img src="docs/assets/size.png" width="100%" alt="Bar chart of app sizes on the iPhone, smaller is better. Bone Native 0.37 megabytes, React Native 11.7, Flutter 14.2, SwiftUI 0.12.">
</picture>

<!-- The numbers are here and in docs/art/numbers.blood. Change both, then draw the charts again. -->

| The same screen | Bone Native | React Native | Flutter | SwiftUI |
|---|---|---|---|---|
| App on the iPhone | 0.37 MB | 11.7 MB | 14.2 MB | **0.12 MB** |
| The same, zipped | 0.18 MB | 4.6 MB | 6.1 MB | **0.02 MB** |
| Memory | **12 MB** | 16 MB | - | 16 MB |

- **It is much smaller than React Native and Flutter.** Both put their own engine into every app, and React Native a JavaScript engine too.
- **SwiftUI is smaller still,** because its engine is part of iOS. If you only need an iPhone app and like Swift, take it.
- **We claim no faster start on the iPhone.** With an earlier build the single runs overlapped, and the present one has not been timed.

### Android

<picture>
  <source media="(max-width: 640px)" srcset="docs/assets/size-android-mobile.png">
  <img src="docs/assets/size-android.png" width="100%" alt="Bar chart of app sizes on Android, smaller is better. Bone Native 0.35 megabytes, React Native 15.0, Flutter 14.5, plain Kotlin 0.03.">
</picture>

| The same screen | Bone Native | React Native | Flutter | Kotlin |
|---|---|---|---|---|
| APK file | 0.35 MB | 15.0 MB | 14.5 MB | **0.03 MB** |
| Unpacked | 0.33 MB | 16.3 MB | 14.9 MB | **0.07 MB** |
| Memory | 30 MB | 88 MB | 136 MB | **25 MB** |
| Cold start | **0.56 s** | 0.81 s | 1.82 s | 0.92 s |

- **Plain Kotlin is smaller still,** for the same reason as SwiftUI: its views and its runtime are part of Android.
- **It starts first in the Android emulator.** That is the middle of ten starts; single runs of ours and React Native overlap. A real phone may differ.

<details>
<summary><b>How this was measured</b></summary>

- **The screen** is the rain app: texts, a round button, a slider and four chips. Ours also calculates its rain sound, the others are silent.
  Their code is in [`bench/same-screen`](bench/same-screen).
- **Versions:** Blood 0.0.23, React Native 0.89.1 without add-ons, Flutter 3.50.4, Xcode 27.0 RC.
- **Size on the iPhone:** release builds for a real iPhone, without debug names and icon. Ours and SwiftUI are compiled for size, the other two with
  their usual release settings. The App Store packs apps a little differently.
- **Memory on the iPhone** comes from the iOS 27 simulator on a cloud Mac, not from an iPhone. It is the middle of seven runs, in turns.
- **Flutter** has no release builds for the simulator, so it has no memory there.
- **Size on Android:** release builds for arm64 only, signed with one test key, no icon. React Native has Hermes and R8 on, Flutter splits by processor and
  leaves out debug names, Kotlin has R8 on and no libraries.
- **Memory and start on Android** are the middle of five and of ten runs, in turns, in an x86 emulator on a quiet machine. It translates arm64 code, which costs
  ours, React Native and Flutter time and memory, but not Kotlin. The starts went from 0.53 to 0.82 s here, 0.68 to 1.00 s in React Native, 1.65 to 2.61 s in
  Flutter and 0.79 to 1.13 s in Kotlin.
- **React Native's APK does not run in that emulator.** We ran a copy with the same code, whose libraries Android unpacks while installing. All raw numbers: [`bench/android-results.md`](bench/android-results.md).
- How size grows in a large app has not been measured.

</details>

## Build it

Both need Blood 0.0.23 from its [releases](https://github.com/anomalyco/blood/releases/tag/v0.0.23), Python 3 and Git.

```sh
git clone https://github.com/tuancookiez-hub/bone-native.git
cd bone-native
```

### iPhone

You need a Mac with Xcode. We used Xcode 27; the apps ask for iOS 17.4 or newer.

```sh
tools/iphone.sh sim examples/rain                          # makes build/sim/Rain.app
xcrun simctl boot "iPhone 17"                              # any simulator you have
open -a Simulator
xcrun simctl install booted build/sim/Rain.app
xcrun simctl launch booted app.tuandev.bonerain
```

`tools/iphone.sh phone examples/rain` builds for a real iPhone. To install that, sign it with your own Apple certificate,
or let [`tools/testflight.sh`](tools/testflight.sh) sign it and send it to TestFlight with your App Store Connect key.

### Android

We build on Linux. You need:

- the Android SDK with build tools, platform tools and one platform, and `ANDROID_HOME` set to its folder
- the NDK (we used 28.2), and `ANDROID_NDK_HOME` set to its folder
- a Java runtime with `keytool`. It only runs Google's signing tool; nothing in the app is Java
- `zip`

```sh
tools/android.sh examples/rain                             # makes build/android/Rain.apk
adb install build/android/Rain.apk                         # an emulator that is running
adb shell am start -n app.tuandev.bonerain/android.app.NativeActivity
```

The app is for arm64 only and asks for Android 9 or newer. We ran it on Android 15 and 11, in an x86 emulator with Google's `google_apis` system image,
which translates arm64. The script signs with a test key it makes itself; set `BONE_KEY` and `BONE_KEY_PASS` for your own.

### Your own app

Copy `examples/hello`, change the names and the id in its `Info.plist`, and give the new folder to either script. Both phones take them from there.
For an icon, add `icon.png` (1024 by 1024) for the iPhone and `icon-192.png` for Android.

`blood check` and `blood test` need no phone tools and also work on Windows.

## Examples

| | It shows |
|---|---|
| [`hello`](examples/hello/app.blood) | The counter above, with its test |
| [`sleep`](examples/sleep/app.blood) | Dozewave, the whole app above: eight calculated sounds, mixes, saving, a sleep timer, drawn icons |
| [`rain`](examples/rain/app.blood) | Rain to fall asleep to. There is no recording: [`rain.blood`](examples/rain/rain.blood) calculates every drop while it plays |
| [`ink`](examples/ink/app.blood) | An SVG drawing, mixed text styles and a font of its own |
| [`tour`](examples/tour/app.blood) | Most of the table above in one app: typing, controls, internet, pages, a long list, questions, sharing, saving |

## How it works

<picture>
  <source media="(prefers-reduced-motion: reduce) and (max-width: 640px)" srcset="docs/assets/how-mobile.png">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/assets/how.png">
  <source media="(max-width: 640px)" srcset="docs/assets/how-mobile.webp">
  <img src="docs/assets/how.webp" width="100%" alt="Diagram. You write app.blood. Bone Native finds only what is new and lays it out with flexbox written in Blood. From there it goes to UIKit, for real iOS views, or to Android, for real Android views. A tap, a slide or a timer goes back to your app.">
</picture>

- **Your app is one compiled program** for each phone. Nothing in it is interpreted.
- **On the iPhone it sends Objective-C messages to UIKit.** [`kit.blood`](bone/kit.blood) lists every one that is used.
- **On Android it calls the system through JNI,** the table of functions that Android gives to native apps. [`java.blood`](bone/java.blood) makes the
  calls and [`droidkit.blood`](bone/droidkit.blood) lists them.
- **Android needs two small Java classes,** one to report taps and other news, one for the screen reader. Blood writes both byte by byte when the app starts,
  in [`dex.blood`](bone/dex.blood). So there is no Java file and no Java compiler.
- **What you see are the phone's own views,** such as its sliders, switches and text fields. Page headers and sheets are drawn by Bone Native.
- **Sound has a thread of its own.** The screen passes it 16 numbers and never makes it wait.

| Folder | What is in it |
|---|---|
| `bone` | The framework. `kit`, `host`, `work` and `start` are the iPhone side; `java`, `dex` and the files that begin with `droid` are the Android side |
| `entry`, `droid` | The functions that iOS and Android call, the same for every app |
| `examples` | The five apps above |
| `tools` | The scripts that build, and the one for TestFlight |
| `bench` | The same screen in other frameworks, the measuring scripts and the robot |
| `docs/art` | The pictures of this page, made with [bloodyframes](https://github.com/tuancookiez-hub/bloodyframes) |

Apps are built for size. If yours calculates a lot, put `BONE_OPT=3` before the build command: it makes the code faster and larger.

After adding a call to `kit.blood` or `java.blood`, run `python tools/names.py`: Blood wants every outside name listed.

## Limits

- **It has run on one real iPhone, with one app, and on no real Android phone.** Not checked there yet: sound with the screen locked, and the sleep timer.
- **No app made with it has been through App Store review.** Apple has accepted one for TestFlight. Use Blood 0.0.23 or newer: programs from 0.0.22 contain two
  private Apple calls (`___ulock_wait`, `___ulock_wake`).
- **Android builds are arm64 only.** When Android closes the app and opens it again, it starts fresh unless you saved your data.
- On the iPhone all rounded corners of a view share one radius. On Android letter spacing is for a whole text. Own fonts keep the weight of their file.
- It is version 0.1.0, and Blood itself is an early pre-alpha. Expect both to change.

## Credits

- [blood-native](https://github.com/erkamyaman/blood-native) by Erkam Yaman (MIT): the views, styles, springs, the search for changes and the test tools began there. It
  runs them inside React Native. If you have a React Native app already, use that one.
- [Blood](https://github.com/anomalyco/blood) by Anomaly: the language and its `audio` package. The look of this page follows the art direction of
  [blood-lang.org](https://blood-lang.org); the pictures are our own.
- [Anton](https://github.com/googlefonts/AntonFont) and [OpenMono](https://github.com/anomalyco/openmono) (SIL Open Font License 1.1) are the letters in the pictures.

Bone Native is MIT licensed. See [LICENSE](LICENSE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
