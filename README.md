<h1 align="center">
<picture>
  <source media="(prefers-reduced-motion: reduce) and (max-width: 640px)" srcset="docs/assets/banner-mobile.png">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/assets/banner.png">
  <source media="(max-width: 640px)" srcset="docs/assets/banner-mobile.webp">
  <img src="docs/assets/banner.webp" width="100%" alt="Bone Native. iPhone and Android apps, Blood to the bone, nothing in between. The name is built from bones, with a skull for the O. Beside it, bones fall into an iPhone and an Android phone and become the same screen on both: a title, a button, a slider.">
</picture>
</h1>

**Bone Native makes iPhone and Android apps in the [Blood](https://blood-lang.org) language.** You describe the screen once, and it keeps the phone's own
views in step with it. There is no Java, Kotlin or JavaScript file, neither in your app nor in the framework. The only Swift is the iPhone's alarm, which Apple offers
to nothing else.

Early work. A first full app made with it runs on a real iPhone, through TestFlight. On Android it has only [run in the emulator](#limits) so far.
An independent project, not affiliated with the Blood team.

[An app](#an-app) · [What works](#what-works) · [Not yet](#not-yet) · [Size and speed](#size-and-speed) · [Build it](#build-it) · [Examples](#examples) · [How it works](#how-it-works) · [Limits](#limits) · [Credits](#credits)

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

test "whoever presses everything sees no old screen" {
    let t = bone.Test.open<State, Msg>(State {}, draw, on)
    t.wander(200)
}
```

A phone gets only what changed. So after every step a test also draws the whole page anew and compares the two: a change that got lost has a name before a person sees it.

## What works

<picture>
  <source media="(prefers-reduced-motion: reduce) and (max-width: 640px)" srcset="docs/assets/features-mobile.png">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/assets/features.png">
  <source media="(max-width: 640px)" srcset="docs/assets/features-mobile.webp">
  <img src="docs/assets/features.webp" width="100%" alt="Six moving samples made of bones. A name is typed on a bone keyboard. A request goes out and a picture of a skull comes back. A long list scrolls past row 500. A page slides in from the side and a sheet from below. A switch turns on and a skull springs larger, with a slider below. A sound wave made of ribs.">
</picture>

Seen in the iPhone simulator and in the Android emulator; a real iPhone has run one app so far. "Add-on" means React Native needs a separate package for it.

| | Bone Native | React Native |
|---|---|---|
| Text, buttons, flexbox, light and dark | yes | yes |
| Switch, spinner, text fields with the keyboard | yes | yes |
| Slider | yes | add-on |
| The phone's own wheel for a time of day or a length | yes, tried in the simulator and the emulator | add-on |
| Pictures from the internet, `fetch` | yes | yes |
| Scrolling pages, sideways strips | yes | yes |
| Lists of 1,000 rows, also with rows of different heights | yes | yes |
| Springs and timers | yes | yes |
| Pages with a header and back, sheets | yes | add-on |
| Questions (alerts), share sheet, links | yes | yes |
| Clipboard, saved data | yes | add-on |
| iPad: turning, windows of any size, sheets in the middle | yes, tried in the simulator; not beside a second app | yes |
| A screen that stays on or gets dark, on iPhone | yes, but no real screen has got dark yet | add-on |
| An alarm that rings, on iPhone (iOS 26) | built, but this version has not rung yet | add-on |
| Notifications that the app plans: at once, later, every day | yes, tried in the simulator and the emulator | add-on |
| Haptics | yes, but not yet checked on a phone | add-on |
| Sound that the app calculates live | yes, heard on a real iPhone | add-on |
| Sound at night on iPhone: a timer that fades out, back after a call, a pause without headphones, buttons on the lock screen | yes, but only tried in the simulator with made-up calls | add-on |
| Sound at night on Android: the same, with a notification, and it goes on when the app is closed | yes, but only tried in the emulator | add-on |
| An alarm on Android that rings when the app is closed, a screen that stays on, dimming | yes, but only tried in the emulator | add-on |
| SVG drawings | yes | add-on |
| Text with mixed styles, own fonts | yes | yes |
| Pull to refresh, rotation, the phone's text size | yes | yes |
| Swiping back from the edge on iPhone, the back gesture on Android | yes | add-on |
| Screen reader: names, roles, pressing, long press, whether your own switch is on | yes, tried with TalkBack in the emulator; never with VoiceOver | yes |
| Dragging, swiping and pinching on any view, rows that are swiped aside, lists put in another order | yes, tried in the simulator and the emulator; pinching only on the iPhone | add-on |
| Tabs at the bottom, each with its own pages | yes, tried in both | add-on |
| Date picker: field, wheels, calendar | yes, tried in both | add-on |
| Choosing photos and files, the camera | photos tried in both, the live camera only in the Android emulator; QR codes only on the iPhone, untried | add-on |
| Video, web pages and maps inside the app | yes, tried in both | add-on |
| Where the phone is | yes, tried in both with a made-up place | add-on |
| Face, fingerprint or PIN; secrets in the phone's safe store | the PIN and the secrets tried in the simulator, on Android the secrets | add-on |
| Links that open the app | own links tried in both; links of a web site not yet | yes |
| Purchases and subscriptions | built, but nothing was ever bought with it | add-on |
| Notifications from a server | built, but none was ever sent | add-on |
| Seeing a change in the running app, with its state kept | yes, 2 to 3 seconds in the simulator and the emulator; a real iPhone installs the app again, untried | yes |
| Released apps in the stores | not yet | yes |

## Not yet

- Everything marked "not yet" above.
- WebSockets, Bluetooth, motion sensors, contacts and calendars, home screen widgets, location and downloads while the app is closed.
- Web and desktop.

If you need any of this today, take React Native.

## Size and speed

### iPhone

<picture>
  <source media="(max-width: 640px)" srcset="docs/assets/size-mobile.png">
  <img src="docs/assets/size.png" width="100%" alt="Bar chart of app sizes on the iPhone, smaller is better. Bone Native 0.41 megabytes, React Native 11.7, Flutter 14.2, SwiftUI 0.12.">
</picture>

<!-- The numbers are here and in docs/art/numbers.blood. Change both, then draw the charts again. -->

| The same screen | Bone Native | React Native | Flutter | SwiftUI |
|---|---|---|---|---|
| App on the iPhone | 0.41 MB | 11.7 MB | 14.2 MB | **0.12 MB** |
| The same, zipped | 0.20 MB | 4.6 MB | 6.1 MB | **0.02 MB** |
| Memory | **12 MB** | 16 MB | - | 16 MB |

- **It is much smaller than React Native and Flutter.** Both put their own engine into every app, and React Native a JavaScript engine too.
- **SwiftUI is smaller still,** because its engine is part of iOS. If you only need an iPhone app and like Swift, take it.
- **We claim no faster start on the iPhone.** With an earlier build the single runs overlapped, and the present one has not been timed.

### Android

<picture>
  <source media="(max-width: 640px)" srcset="docs/assets/size-android-mobile.png">
  <img src="docs/assets/size-android.png" width="100%" alt="Bar chart of app sizes on Android, smaller is better. Bone Native 0.39 megabytes, React Native 15.0, Flutter 14.5, plain Kotlin 0.03.">
</picture>

| The same screen | Bone Native | React Native | Flutter | Kotlin |
|---|---|---|---|---|
| APK file | 0.39 MB | 15.0 MB | 14.5 MB | **0.03 MB** |
| Unpacked | 0.38 MB | 16.3 MB | 14.9 MB | **0.07 MB** |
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
- **Our sizes are from 26 December 2026,** after rows of any height, notifications and more for screen readers came in. Our memory and start times are from the build of the day before,
  which was 0.37 MB on the iPhone and 0.35 MB on Android.
- **The version after that, with gestures and all the other new parts,** makes the same screen 0.44 MB on the iPhone (0.22 MB zipped) and 0.43 MB on Android. The tables and pictures above
  still show the build before it. `examples/parts`, which uses everything, is 0.68 MB on the iPhone and 1.8 MB on Android with Google's shop library.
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
- the NDK (we used 28.2), and `ANDROID_NDK_HOME` set to its folder. On Linux its clang also needs the system's own linker files, which come with `gcc`
- a Java runtime with `keytool`. It only runs Google's signing tool; nothing in the app is Java
- `zip`

```sh
tools/android.sh examples/rain                             # makes build/android/Rain.apk
adb install build/android/Rain.apk                         # an emulator that is running
adb shell am start -n app.tuandev.bonerain/bone.Main
```

The app is for arm64 only and asks for Android 9 or newer. We ran it on Android 15 and 11, in an x86 emulator with Google's `google_apis` system image,
which translates arm64. The script signs with a test key it makes itself; set `BONE_KEY` and `BONE_KEY_PASS` for your own.

### Your own app

```sh
python tools/new.py ../my-app --name "My App" --id com.me.myapp
```

This makes a small app that works, and shows it in a running simulator or emulator. After that, every save of `app.blood` shows there by itself. If your computer
lacks something, it says what. The name and the id are in the app's `Info.plist`, for both phones.

To build it without that, or to run its tests without a phone:

```sh
tools/iphone.sh sim ../my-app
tools/android.sh ../my-app
python tools/names.py ../my-app && blood test              # its tests, without a phone
```

An app that sets an alarm (`cmds.alarm_set`) says so in its `Info.plist` with `<key>BoneAlarm</key><true/>`. Only then does the Android app get the permissions,
the two classes and the sound that this needs, about 40 KB. On the iPhone it adds an extension with the id `YOUR-ID.alarm` and needs iOS 26. `v.on_news` tells whether the phone took it.

An app that shows notifications (`cmds.notify`, `cmds.notify_daily`) says `<key>BoneNotify</key><true/>` there. The first one asks the person for permission.
`v.on_news` hears `opened ID` when one is tapped, also when that tap started the app.

Other features ask in the same way, so that no app carries permissions or libraries that it does not use:

| Key in `Info.plist` | For | Also needs |
|---|---|---|
| `BoneCamera` | camera, and photos on the iPhone | `NSCameraUsageDescription`, for films `NSMicrophoneUsageDescription` |
| `BoneVideo`, `BoneWeb`, `BoneMaps` | films, web pages, maps | On Android the map uses [OpenStreetMap's tiles](https://operations.osmfoundation.org/policies/tiles/) unless you name others. An app with many people should |
| `BoneLocation` | where the phone is | `NSLocationWhenInUseUsageDescription` |
| `BoneFace` | face, fingerprint or PIN | `NSFaceIDUsageDescription` |
| `CFBundleURLTypes`, `BoneDomain` | links that open the app | for a web site, its two files under `/.well-known` |
| `BoneShop` | purchases | your products in the stores |
| `BonePush` | notifications from a server | Android: `google-services.json` in the app's folder. iPhone: push switched on for the App ID |

With `BoneShop` or `BonePush` the Android build fetches Google's own Java libraries, each checked against [a list](tools/libs/lock.txt), and the app grows by about 1 MB.
The parts of Bone Native that an app does not call are left out of it.

### See changes at once

```sh
python tools/live.py ../my-app                             # a running simulator and emulator, or an Android phone
```

Every time you save, the running app takes the new code and keeps its state. A mistake shows as a message over the app, with file and line, and the old code goes on.
Apps you build for others have none of this in them.

For the iPad, add 2 to `UIDeviceFamily` in the `Info.plist`; the script adds the icons and that the app turns in all directions there, which Apple wants.

For an icon, add `icon.png` (1024 by 1024) for the iPhone and `icon-192.png` for Android.

`blood check` and `blood test` need no phone tools and also work on Windows. GitHub runs them for every example after each push, and builds for both phones.

## Examples

| | It shows |
|---|---|
| [`hello`](examples/hello/app.blood) | The counter above, with its test |
| [`rain`](examples/rain/app.blood) | Rain to fall asleep to. There is no recording: [`rain.blood`](examples/rain/rain.blood) calculates every drop while it plays |
| [`ink`](examples/ink/app.blood) | An SVG drawing, mixed text styles and a font of its own |
| [`alarm`](examples/alarm/app.blood) | An alarm, a dark screen that stays on, and sound until it rings |
| [`parts`](examples/parts/app.blood) | Gestures and tabs, dates, photos, camera, film, web page, map, location, secrets, links and purchases |
| [`tour`](examples/tour/app.blood) | Most of the table above in one app: typing, controls, internet, pages, long lists, notifications, questions, sharing, saving |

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
- **Android needs six small Java classes,** for the page, taps and other news, the screen reader, and sound that goes on in the background. The build writes them byte by
  byte with a Blood program, [`classes.blood`](tools/classes.blood). So there is no Java file and no Java compiler. An app with an alarm gets two more, which ring without
  the app, and one with notifications gets two others. For the alarm, Android's alarm clock starts our own sound, softly, and a minute later a second alarm checks that it plays. If not, a notification rings instead.
- **What you see are the phone's own views,** such as its sliders, switches and text fields. Page headers and sheets are drawn by Bone Native.
- **Some things Apple offers to Swift only,** such as Live Activities. Bone Native has only the alarm, in [`tools/ios`](tools/ios), but an app may bring its own `ios/build.sh`:
  [`tools/iphone.sh`](tools/iphone.sh) runs it and links what it makes. Calls of a module that Bone Native does not know go to the app's class `BoneAddon`.
  It answers by posting the notification `BoneNews` with a text, which `v.on_news` hears, once the framework has called its module `app` with `ready`
  and posted `BoneReady`. After its alarm rang, sound that the alarm cut off stays off; after a call it comes back.
- **Sound has a thread of its own.** The screen passes it 64 numbers and never makes it wait.

| Folder | What is in it |
|---|---|
| `bone` | The framework. `kit`, `host`, `work` and `start` are the iPhone side; `java` and the files that begin with `droid` are the Android side |
| `entry`, `droid` | The functions that iOS and Android call, the same for every app |
| `examples` | The six apps above |
| `tools` | The scripts that build, and the one for TestFlight |
| `bench` | The same screen in other frameworks, the measuring scripts and the robot |
| `docs/art` | The pictures of this page, made with [bloodyframes](https://github.com/tuancookiez-hub/bloodyframes) |

Apps are built for size. If yours calculates a lot, put `BONE_OPT=3` before the build command: it makes the code faster and larger.

After adding a call to `kit.blood` or `java.blood`, run `python tools/names.py`: Blood wants every outside name listed.

## Limits

- **It has run on one real iPhone, with one app, and on no real Android phone.** Not checked there yet: sound with the screen locked, and the sleep timer.
- **No app made with it has been through App Store review.** Apple has accepted one for TestFlight. Use Blood 0.0.23 or newer: programs from 0.0.22 contain two
  private Apple calls (`___ulock_wait`, `___ulock_wake`).
- **An alarm on Android is lost when the person ends the app with "Force stop"** in the settings, until the app is opened again. Android does that to every app.
  On a phone with a PIN it rings before the first unlock after a restart, but the app itself can only show after it.
- **Notifications on Android may come some minutes late** while the phone sleeps, and "Force stop" ends them too. They show the system's bell, not the app's icon.
- **A list with rows of different heights guesses those it has not seen,** so its scroll bar can be a little off until then.
- **Android builds are arm64 only.** When Android ends the whole app, it starts fresh unless you saved your data.
- On the iPhone all rounded corners of a view share one radius. On Android letter spacing is for a whole text. Own fonts keep the weight of their file.
- It is version 0.1.0, and Blood itself is an early pre-alpha. Expect both to change.

## Credits

- [blood-native](https://github.com/erkamyaman/blood-native) by Erkam Yaman (MIT): the views, styles, springs, the search for changes and the test tools began there. It
  runs them inside React Native. If you have a React Native app already, use that one.
- [Blood](https://github.com/anomalyco/blood) by Anomaly: the language and its `audio` package. The look of this page follows the art direction of
  [blood-lang.org](https://blood-lang.org); the pictures are our own.
- [Anton](https://github.com/googlefonts/AntonFont) and [OpenMono](https://github.com/anomalyco/openmono) (SIL Open Font License 1.1) are the letters in the pictures.

Bone Native is MIT licensed. See [LICENSE](LICENSE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Support

<a href="https://ko-fi.com/tuandev"><img src="https://raw.githubusercontent.com/tuancookiez-hub/.github/main/assets/kofi.png" width="640" alt="Buy me a coffee: scan the code or click to open ko-fi.com/tuandev"></a>
