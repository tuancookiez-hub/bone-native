<h1 align="center">
<picture>
  <source media="(prefers-reduced-motion: reduce) and (max-width: 640px)" srcset="docs/assets/banner-mobile.png">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/assets/banner.png">
  <source media="(max-width: 640px)" srcset="docs/assets/banner-mobile.webp">
  <img src="docs/assets/banner.webp" width="100%" alt="Bone Native. iPhone and Android apps, Blood to the bone, nothing in between. The name is built from bones, with a skull for the O. Beside it, bones fall into an iPhone and an Android phone and become the same screen on both: a title, a button, a slider.">
</picture>
</h1>

<p align="center">
  <a href="https://github.com/tuancookiez-hub/bone-native/blob/main/LICENSE"><img src="https://img.shields.io/github/license/tuancookiez-hub/bone-native" alt="MIT license"></a>
  <a href="https://blood-lang.org"><img src="https://img.shields.io/badge/written%20in-Blood-DC1F3A" alt="Written in Blood"></a>
  <a href="https://github.com/tuancookiez-hub/bone-native#build-it"><img src="https://img.shields.io/badge/platform-iOS%20%7C%20Android-555" alt="iOS and Android"></a>
  <a href="https://github.com/tuancookiez-hub/bone-native/releases/latest"><img src="https://img.shields.io/github/v/release/tuancookiez-hub/bone-native" alt="Latest release"></a>
  <a href="https://github.com/tuancookiez-hub/bone-native/commits/main"><img src="https://img.shields.io/github/last-commit/tuancookiez-hub/bone-native" alt="Last commit"></a>
  <a href="https://github.com/tuancookiez-hub/bone-native/actions/workflows/check.yml"><img src="https://img.shields.io/github/actions/workflow/status/tuancookiez-hub/bone-native/check.yml?branch=main&label=check" alt="Check workflow"></a>
</p>

**Bone Native makes iPhone and Android apps in the [Blood](https://blood-lang.org) language.** You describe the screen once, and it keeps the phone's own
views in step with it. There is no Java, Kotlin or JavaScript file, neither in your app nor in the framework. The only Swift is the iPhone's alarm, and small parts of the kits for
widgets and Siri, which Apple offers to nothing else.

Early work. [Dozewave](https://apps.apple.com/us/app/dozewave/id6852057073), an app made with it, is in the App Store. On Android it has only [run in the emulator](#limits) so far, and no app made with it is in Google Play.
An independent project, not affiliated with the Blood team.

**[Try it in your browser](https://tuancookiez-hub.github.io/bone-native/)**: the guide with a search, and seven examples that run there.

[Guide](docs/guide/README.md) · [An app](#an-app) · [On every phone](#see-it-on-every-phone) · [What works](#what-works) · [Not yet](#not-yet) · [Size and speed](#size-and-speed) · [Build it](#build-it) · [Examples](#examples) · [How it works](#how-it-works) · [Limits](#limits) · [Credits](#credits)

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

The [guide](docs/guide/README.md) begins with [a first app](docs/guide/first-app.md), step by step, and has a short page for each subject.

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

## See it on every phone

<img src="docs/assets/side-by-side.png" width="100%" alt="The preview in a browser: one iPhone 17 large enough to read, beside it an iPhone 17 Pro Max, an iPhone 13 mini, an iPhone SE, a Pixel 10 and a Galaxy S25 with the same app. At the right the result of the check: works on 6 of 6 phones.">

`bone dev --browser` shows your app on 24 models side by side while you write it, on Windows, Linux or a Mac, without a simulator. What you do on one phone happens on all. **Check** presses through the app on each of them and says where it stops, what is cut off and what cannot be reached.

- **How close is it?** 92 of 100 for an iPhone 17 and for a Pixel, against pictures of a real simulator (iOS 26.5) and emulator (Android 15) on 13 pages, on 1 January 2027. Every line broke at the same place. `tools/match.py` measures it and says how.
- **What it is not:** a phone. Speed, sound, the camera and what only the system does are not in it.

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
| Pictures from the internet, `fetch` | yes. Pictures are decoded at the size they are shown, and kept in memory and on disk | yes |
| Requests that are cancelled, have a time limit and say why they failed | yes, tried in the simulator and the emulator | yes |
| WebSockets | yes, tried in the simulator and the emulator | yes |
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
| Letters with a gradient, an outline or a glow, numbers that roll, titles that arrive letter by letter | yes, tried in the simulator and the emulator | add-on |
| Small sounds for a tap, success or an error, calculated by the app | built, but nobody has heard them on a phone yet | add-on |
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
| Seeing a change in the running app, with its state kept | yes, 2 to 3 seconds in the simulator and the emulator; on a real iPhone untried | yes |
| Pages that run from the right, for Arabic and Hebrew | rows, texts and `padding_start` turn, tried in the simulator and the emulator; swipes and page changes turn too, tried in both; strips begin at the right, but that is only compiled so far; swiped pages and sideways lists still begin at the left | yes |
| An app that opens where it was, after the phone ended it | yes, tried in the simulator and the emulator | add-on |
| Updates without a store, signed, and back again when one fails | yes, tried in the simulator and the emulator | add-on |
| An app in several languages, with plurals and a choice that is remembered | yes, tried in the simulator and the emulator | add-on |
| Released apps in the stores | App Store: one, [Dozewave](https://apps.apple.com/us/app/dozewave/id6852057073). Google Play: not yet | yes |

## New, tried only by a test app

These are new. A test app (`examples/check`) went through most of them on an Android emulator and an iPhone simulator, and most worked. Some were seen on one of the two only, and a few are only compiled, such as filling in passwords, signing in with Apple or Google,
own server keys, new code on a real iPhone and Bone Player. We have not tried them on a real phone. [The guide](docs/guide/README.md) shows how each is used, and what one of the phones lacks.

- **Lists:** rows that keep their views when others go or move, chats, grids, headings that stay, swiped pages, zooming, headers that shrink.
- **Pages and parts:** menus, a theme, checkboxes, choices, drop-downs, short messages, cards, forms, tables, 95 icons, a drawer, two pages side by side, sheets of any height, a search field in the header.
- **Looks and text:** moving GIFs, blur, views that come and go, more gradients and shadows, masks, double tap, text that can be marked, links found in a text, buttons above the keyboard, progress bars.
- **Data and internet:** a database, own files, sending files with progress, transfers that go on in the background, a refresh now and then, cookies, own server keys, hashes and encryption, signing in.
- **The phone:** sound files, recording, saving and cutting photos, mail, messages, printing, battery, addresses, screenshots, planned notifications with buttons and answers.
- **For everyone:** several languages, dates, numbers and money as the person writes them, more words and actions for screen readers.
- **For developers:** add-ons, app bundles (`.aab`) for Google Play, Apple's privacy file, an inspector, recorded tests, Android builds on Windows, crash reports, new code on a real iPhone, help with new Blood versions, a preview in the browser,
  Bone Player, which runs an app without installing it, and an app as one screen of an app in Swift or Kotlin.
- **Bars and movement:** the iPhone's own bars and tabs with glass from iOS 26 on, pictures that fly from page to page, movements that the phone does alone, phones that fold.
- **Drawing and input:** a canvas, small shaders, keyboard shortcuts, mouse and pencil, dragging from app to app, the menu on the app's icon, films in a small window with subtitles, maps with areas and joined pins.
- **Less work for the phone:** parts of a page that are not drawn anew, heavy work beside the screen. Not measured yet.

**Kits** are add-ons that we make ourselves, for what only some apps need: [contacts, calendar, motion, speech, widgets, Bluetooth, NFC, health, places while the app is closed, Siri, proof that an app is genuine, and on the iPhone what other apps share](kits/README.md). In the test app they build and answer. Nobody has yet
put a widget on a home screen, asked Siri, or used Bluetooth, tags, health data or the proof with real devices.
The kits for widgets and Siri have a small part in Swift, because Apple offers those to Swift alone.

## Known problems

- **iPhone:** what is new in `v.keep_state` can still be lost when the app is ended without a warning. Before it was also written at the moment of leaving, a test in a simulator lost it in 7 of 90 tries; since then in none of 45, each ended after a second. The older text stayed each time. Keep what must not be lost with `cmds.save` or in a file.
- **Android:** the kit `away` told of its area in the last run in the emulator, and of none in those before. Not tried on a real phone.
- **iPhone:** swiping back from the edge worked in earlier versions. In this one nobody has seen it, because our test tool cannot make that swipe.
- **iPhone:** once, reading aloud did not say which word it was at.
- **iPhone:** in the last two runs of the test app, a recording once told no loudness, and `cmds.mark` once marked nothing in a field that was just getting the keyboard. Each passed in the other run. The second time the simulator stood still for some seconds before; we do not know the cause for certain.

## Not yet

- Everything marked "not yet" above.
- This version on a real phone by us, VoiceOver used by a person, real purchases and push messages. @riixly runs a music player made with a copy of Bone Native on a Pixel 10.
- Web, desktop, watches and TVs: Bone Native is for phones and tablets.

If you need any of this today, take React Native.

## Size and speed

**The sizes in the pictures and tables belong to an older version, that of 26 December 2026.** The version after it made the same screen 0.44 MB on the iPhone and 0.43 MB on Android. That of 29 December makes it 0.42 MB on Android,
37 KB more than before the last big merge, and 0.47 MB on the iPhone, 51 KB more. Memory stayed about the same: 32 MB on Android and 14 MB on the iPhone. Measured on
29 December in a busy emulator and simulator. Memory and start times are
from the build of 25 December.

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
- **The version after that, with gestures and all the other new parts,** made the same screen 0.44 MB on the iPhone (0.22 MB zipped) and 0.43 MB on Android. The tables and pictures above
  still show the build before it. `examples/parts`, which used everything there was, was 0.68 MB on the iPhone and 1.8 MB on Android with Google's shop library. For the present version see above.
- How size grows in a large app has not been measured.

</details>

## Build it

The quickest way. It puts Blood, Clang and what a test needs into one folder that you can delete, and needs no administrator:

```sh
# Windows, in PowerShell
irm https://raw.githubusercontent.com/tuancookiez-hub/bone-native/main/tools/setup.ps1 | iex
# Mac and Linux
curl -fsSL https://raw.githubusercontent.com/tuancookiez-hub/bone-native/main/tools/setup.sh | sh

bone new my-shop --starter shop --browser                  # also list, signin and tabs; without --starter a small counter
```

The [first lesson](docs/guide/first-app.md) goes on from there. No Mac? A new app brings a workflow with which GitHub builds it for both phones: [without a Mac](docs/guide/without-a-mac.md).

What follows is the way by hand.

Both need Blood 0.0.28 from its [releases](https://github.com/anomalyco/blood/releases/tag/v0.0.28), Clang, Python 3.9 or later and, on Windows, Git.

```sh
git clone https://github.com/tuancookiez-hub/bone-native.git
cd bone-native
```

Or take the zip of the [latest release](https://github.com/tuancookiez-hub/bone-native/releases/latest), which has the framework, the kits, the examples and the tools. What each version brings is in [CHANGELOG.md](CHANGELOG.md).

### One command

Put the folder `bin` on your PATH. Then `bone` works from any folder, and inside an app's folder it takes that app:

```sh
bone doctor                                                # what this computer lacks, in plain words
bone new my-app                                            # a small app, shown in a running simulator or emulator
bone dev --browser                                         # the app on many phones side by side, in your browser, without a phone, a Mac or an SDK
bone check                                                 # can it work on the phones people have? The button Check in the browser also presses through it
bone dev                                                   # shows every change at once
bone test                                                  # the tests, without a phone
bone build ios                                             # on a Mac: for the simulator, or with --phone for an iPhone
bone build android                                         # an .apk, or with --bundle an .aab for Google Play
bone slow                                                  # what makes it slow, page by page
bone publish                                               # what would stop it in a store? Then: bone publish ios, bone publish android, bone publish pictures
bone crashes                                               # the reports of crashes from all phones, when the app sends them
bone move                                                  # newer versions of Bone Native, and back
```

It calls the scripts below. `doctor`, `new`, `test` and both builds run on GitHub's machines after every change, and the first three also on Windows. `bone dev` we have not tried yet, only the script behind it.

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

The app is for arm64 only unless you set `BONE_ABIS` (see [Limits](#limits)), and asks for Android 9 or newer. We ran it on Android 15 and 11, in an x86 emulator with Google's `google_apis` system image,
which translates arm64. The build ends with an error when a library in the app does not fit the memory pages of 16 KB that newer phones have. The script signs with a test key it makes itself; set `BONE_KEY` and `BONE_KEY_PASS` for your own.

### Your own app

```sh
python tools/new.py ../my-app --name "My App" --id com.me.myapp
```

This makes a small app that works, with an `AGENTS.md` that tells a coding agent how to work on it, and shows it in a running simulator or emulator. After that, every save of `app.blood` shows there by itself. If your computer
lacks something, it says what. The name and the id are in the app's `Info.plist`, for both phones.

To build it without that, or to run its tests without a phone:

```sh
tools/iphone.sh sim ../my-app
tools/android.sh ../my-app
bin/bone test ../my-app                                    # its tests, without a phone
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
| `BoneBackground`, `BoneRefresh`, `BoneOnline` | transfers without the app, a refresh now and then, whether there is internet | |
| `BoneAudio`, `BoneMic` | sound files with the screen off, recording | `NSMicrophoneUsageDescription` for recording |
| `BoneSave`, `BonePhotos` | saving to the photo library, reading all of it | see [the guide](docs/guide/phone.md) |
| `BoneMail`, `BoneReview`, `BoneAddress`, `BoneScreenshots`, `BoneTrack` | mail and messages, a review, addresses, screenshots, Apple's question about tracking | see [the guide](docs/guide/phone.md) |
| `BoneNoBackup` | the app's data stays out of the phones' backups | see [the guide](docs/guide/saving.md#no-backup) |
| `BoneParts` | parts that the build does not see in the code | see [the guide](docs/guide/developing.md) |
| `BonePins` | only the keys of your own server | a spare key. Read [the guide](docs/guide/internet.md) first: a lost key locks everybody out |
| `BonePush` | notifications from a server | Android: `google-services.json` in the app's folder. iPhone: push switched on for the App ID |

With `BoneShop` or `BonePush` the Android build fetches Google's own Java libraries, each checked against [a list](tools/libs/lock.txt), and the app grows by about 1 MB.
The parts of Bone Native that an app does not call are left out of it.

### The internet

```blood
if s.loading {
    v.fetch("get", bone.Request { url: "https://example.com/list", timeout: 20.0 }) { move r => .Loaded(r.why, r.status, r.body.clone()) }
}
```

- The request runs while `draw` asks for it. Leave it out, or call `cmds.cancel("get")`, and it is stopped: no answer comes any more. For one inside other views the path is
  like that of `cmds.focus`, such as `"page/get"`.
- `r.ok` is false when no answer came, and `r.why` says why: `.Offline`, `.Timeout`, `.NoHost`, `.Refused`, `.Insecure`, `.BadAddress`, `.TooLarge` or `.Broken`. A 404 is an answer.
  Android cannot tell `.Offline` from `.NoHost`.
- `timeout` is for the whole request, in seconds. Without one it is five minutes, or less when the server says nothing for a minute (30 seconds on Android).
- In a test, `t.reply("http", 200, "body")` answers and `t.fail_fetch(.Timeout)` fails.

A line that stays open is a WebSocket:

```blood
cmds.sock_open("chat", "wss://example.com/chat")           // also with bone.SockOptions { protocol, headers, limit }
cmds.sock_send("chat", "hello")
cmds.sock_close("chat")
```

What happens on it comes to `v.on_news`. `if bone.read_sock(text) is .Some(n)` gives its name and `n.what`: `.Opened`, `.Text(text)`, `.Closed(code, reason)` or `.Failed(why)`. Texts sent before
it is open wait. A message above `limit` (1 MB) ends the line, and messages of bytes are skipped. A line that broke is not opened again by itself, and iOS cuts all lines when it puts the app to sleep.
In a test, `t.sock_opens("chat")`, `t.sock_says("chat", "hi")`, `t.sock_closes("chat")` and `t.sock_fails("chat", .Offline)` play the server, and `t.sock_sent("chat")` has what the app sent.

### Updates without a store

An app can bring its own code up to date: it asks while its first page plays, loads the update, and starts anew into it. [`examples/update`](examples/update/app.blood) does that, and shows the number of the
update at the bottom left. On Android only, `BoneUpdateAuto` of `true` lets the framework ask by itself.

```blood
v.updates("update", bone.Updates { now: true, wait: 3.0 }) { move u => .Asked(u.what) }
```

- It asks while `draw` has it. The answer is `.Nothing`, `.Ready`, `.Late` or `.Failed`, with `u.number`, `u.note` and `u.why`. After `wait` seconds it is `.Late` in any case, and the download goes on for the
  next start. With `now` the app starts into an update at once; without it at the next start, or when you call `cmds.use_update()`.
- `v.env.update` is the number that runs, and 0 the version from the store.
- On Android, `BoneUpdateAuto` of `true` asks by itself. Without it, and on the iPhone, only `v.updates` asks. A development build does not ask by itself.

To publish one you need the program `openssl`, which comes with Git for Windows, on a Mac also `brew install llvm lld`, because Apple's compiler cannot make WebAssembly, and any web server with https that shows a folder:

```sh
bone update keys                                           # once: makes your keys, and says what belongs into Info.plist
bone update publish ../updates --note "Larger buttons"     # builds, signs, and puts it into the folder
bone update publish ../updates --again 2                   # brings update 2 back, --store the version from the store
bone update serve ../updates                               # for trying it with a simulator or an emulator on this computer
```

The private key stays in `~/.bone/keys`, outside your project. Whoever has it can put code into your app on every phone, and without it you can publish nothing more, so keep a copy.

| Key in `Info.plist` | |
|---|---|
| `BoneUpdateURL` | the folder on your server, with https |
| `BoneUpdateKey` | your public key. Both are in the compiled app, so an update cannot change them |
| `BoneUpdateNumber` | for a new version in the stores: the last update that it has in it already. Phones then take only later ones |
| `BoneUpdateWhen` | Android, with `BoneUpdateAuto`: `quiet` (the usual) or `now`. Quiet waits until nobody has looked for ten minutes and nothing plays or records |
| `BoneUpdateAuto` | Android only. `true` lets the framework ask by itself. Without it, false |

- **Checked twice.** An app takes only what was signed with your key, for this app, with a higher number than it ever had, and with the right size and SHA-256. It checks the signature and the sum again before
  each start.
- **A bad update ends by itself.** After two starts in which it did not live for a few seconds, the last good one runs again, or else the version from the store, and that number never comes back. One that had
  begun well before gets five.
- **What an update cannot bring:** another sound that the app calculates, and other pictures and fonts of the app's folder: those of the installed app stay. Nor a permission, or a part of Bone Native that the
  installed app does not have, such as its first `v.fetch`. Such an update does not fit the installed apps, so they leave it alone, and you need a new version in the stores.
- **The stores' rules.** An update is WebAssembly, which an interpreter in the app reads, and never machine code. Apple's
  [license agreement](https://developer.apple.com/support/terms/apple-developer-program-license-agreement/) (3.3.1 B) allows interpreted code that does not change what the app is for; its
  [review guidelines](https://developer.apple.com/app-store/review/guidelines/) (2.5.2) say more strictly that an app may not load code that changes its features. Google Play
  [forbids](https://support.google.com/googleplay/android-developer/answer/9888379) apps to update themselves and to load executable code, except for code in an interpreter that reaches Android only indirectly.
  Read both before you rely on it. No app that updates itself has been through a review: Dozewave does not do it.
- **Tried so far:** the rules above in tests with broken files, wrong keys, cut downloads, a full disk and an end at every step, and Android's part with a real server and real signatures on a PC. On a simulator and an emulator `examples/update` changed from update 0 to 1 while its first page was shown, and kept it without a server. On both it also went on with 1 by itself when update 2 broke. It has not run on a real phone yet.

### See changes at once

```sh
python tools/live.py ../my-app                             # a running simulator and emulator, or an Android phone
```

Every time you save, the running app takes the new code and keeps its state. A mistake shows as a message over the app, with file and line, and the old code goes on.
Apps you build for others have none of this in them.

For the iPad, add 2 to `UIDeviceFamily` in the `Info.plist`; the script adds the icons and that the app turns in all directions there, which Apple wants.

For an icon, add `icon.png` (1024 by 1024) beside `app.blood`. Both phones get theirs from it, and Android cuts it into its own shape. Layers of your own, dark and tinted icons and a start screen with a logo are in
[Icon and start screen](docs/guide/icon-and-start.md), several languages in [Languages](docs/guide/languages.md). Languages were tried in the simulator and the emulator, icons and start screens are only compiled so far.

`blood check` and `blood test` need no phone tools and also work on Windows. GitHub runs them for every example after each push, and builds for both phones.

## Examples

| | It shows |
|---|---|
| [`hello`](examples/hello/app.blood) | The counter above, with its test |
| [`rain`](examples/rain/app.blood) | Rain to fall asleep to. There is no recording: [`rain.blood`](examples/rain/rain.blood) calculates every drop while it plays |
| [`looks`](examples/looks/app.blood) | The four usual kinds of text, a number that rolls, a title that arrives, and small sounds |
| [`ink`](examples/ink/app.blood) | An SVG drawing, mixed text styles and a font of its own |
| [`alarm`](examples/alarm/app.blood) | An alarm, a dark screen that stays on, and sound until it rings |
| [`parts`](examples/parts/app.blood) | Gestures and tabs, dates, photos, camera, film, web page, map, location, secrets, links and purchases |
| [`reach`](examples/reach/app.blood) | Letters in English and Arabic: a page that runs from the right with `v.rtl`, and an app that opens where it was with `v.keep_state` |
| [`talk`](examples/talk/app.blood) | A WebSocket, a request that is cancelled, and what is said when one fails |
| [`pictures`](examples/pictures/app.blood) | A long list of large photos from the internet |
| [`update`](examples/update/app.blood) | An app that brings itself up to date while its first page plays |
| [`list`](examples/list/app.blood) | The shopping list of the guide's [first lesson](docs/guide/first-app.md) |
| [`words`](examples/words/app.blood) | An app in English, Arabic, Spanish and Polish, with a start screen |
| [`tour`](examples/tour/app.blood) | Most of the table above in one app: typing, controls, internet, pages, long lists, notifications, questions, sharing, saving |

## How it works

In short here, and in full in [docs/architecture.md](docs/architecture.md).

<picture>
  <source media="(prefers-reduced-motion: reduce) and (max-width: 640px)" srcset="docs/assets/how-mobile.png">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/assets/how.png">
  <source media="(max-width: 640px)" srcset="docs/assets/how-mobile.webp">
  <img src="docs/assets/how.webp" width="100%" alt="Diagram. You write app.blood. Bone Native finds only what is new and lays it out with flexbox written in Blood. From there it goes to UIKit, for real iOS views, or to Android, for real Android views. A tap, a slide or a timer goes back to your app.">
</picture>

- **Your app is one compiled program** for each phone. Nothing in it is interpreted, unless it loads an [update without a store](#updates-without-a-store).
- **On the iPhone it sends Objective-C messages to UIKit.** [`kit.blood`](bone/kit.blood) lists every one that is used.
- **On Android it calls the system through JNI,** the table of functions that Android gives to native apps. [`java.blood`](bone/java.blood) makes the
  calls and [`droidkit.blood`](bone/droidkit.blood) lists them.
- **Android needs six small Java classes,** for the page, taps and other news, the screen reader, and sound that goes on in the background. The build writes them byte by
  byte with a Blood program, [`classes.blood`](tools/classes.blood). So there is no Java file and no Java compiler. An app with an alarm gets two more, which ring without
  the app, and one with notifications gets two others. For the alarm, Android's alarm clock starts our own sound, softly, and a minute later a second alarm checks that it plays. If not, a notification rings instead.
- **What you see are the phone's own views,** such as its sliders, switches and text fields. Page headers and sheets are drawn by Bone Native.
- **Some things Apple offers to Swift only,** such as Live Activities. The core has only the alarm, in [`tools/ios`](tools/ios), and the kits for widgets and Siri have their own parts. An app may bring its own `ios/build.sh`:
  [`tools/iphone.sh`](tools/iphone.sh) runs it and links what it makes. Calls of a module that Bone Native does not know go to the app's class `BoneAddon`.
  It answers by posting the notification `BoneNews` with a text, which `v.on_news` hears, once the framework has called its module `app` with `ready`
  and posted `BoneReady`. After its alarm rang, sound that the alarm cut off stays off; after a call it comes back.
- **Sound has a thread of its own.** The screen passes it 64 numbers and never makes it wait.

| Folder | What is in it |
|---|---|
| `bone` | The framework. `kit`, `host`, `work`, `start` and the files that end in `phone` are the iPhone side; `java` and those with `droid` in their name are the Android side |
| `entry`, `droid` | The functions that iOS and Android call, the same for every app |
| `examples` | The apps above |
| `tools` | The scripts that build, and the one for TestFlight |
| `bench` | The same screen in other frameworks, the measuring scripts and the robot. `java` tries Android's internet and updates on a PC, see `tools/javatest.py` |
| `docs/guide` | The guide |
| `docs/art` | The pictures of this page, made with [bloodyframes](https://github.com/tuancookiez-hub/bloodyframes) |

Apps are built for size. If yours calculates a lot, put `BONE_OPT=3` before the build command: it makes the code faster and larger.

After adding a call to `kit.blood` or `java.blood`, run `python tools/names.py`: Blood wants every outside name listed.

### How an update runs

`tools/ota_module.py` builds your app's code and the part of the framework that calls it as WebAssembly without a single import. An app with `v.updates` has the interpreter [wasm3](https://github.com/wasm3/wasm3) in it.
For each step the update gets what the phone has to say, and answers with the finished tree. The installed app checks every number of that, and does all the rest as always: comparing, layout, views, sound.

- An update that stops, takes too long or answers nonsense is given up at once, and the compiled app begins in its place, in the same process.
- One change on a screen with 30 rows took about 0.5 ms as an update and 0.03 ms compiled, with 100 rows 1.2 to 1.4 and 0.1 ms, with 300 rows 3.5 to 4.3 and 0.2 to 0.3 ms. That is our part alone, on a PC.
- All processor work of the app for one change, median of three rounds, by [`bench/pace/update.sh`](bench/pace/update.sh): in the Android emulator 18.7 ms compiled and 20.4 as an update with 30 rows, 23.1 and 37.7
  with 300. In the iPhone simulator 0.85 and 1.02 ms, and 1.20 and 2.68. It does not add up: an update takes the place of the one before, and the next version from the store is compiled again.
- A module has 260 to 540 KB, or 96 to 190 KB with gzip.
- `python3 tools/ota/try.py examples/hello` gives the same taps, texts, timers and frames to an app and to its update, and stops at the first difference.

## Limits

- **We have tried it on one real iPhone, with one app, and on no real Android phone.** Not checked there yet: sound with the screen locked, and the sleep timer.
- **One app made with it has been through App Store review:** [Dozewave](https://apps.apple.com/us/app/dozewave/id6852057073). None has been through that of Google Play.
- **It needs Blood 0.0.28.** `bone doctor` says when yours is another.
- **An alarm on Android is lost when the person ends the app with "Force stop"** in the settings, until the app is opened again. Android does that to every app.
  On a phone with a PIN it rings before the first unlock after a restart, but the app itself can only show after it.
- **Notifications on Android may come some minutes late** while the phone sleeps, and "Force stop" ends them too. They show the system's bell, not the app's icon.
- **A list with rows of different heights guesses those it has not seen,** so its scroll bar can be a little off until then.
- **Android builds are arm64 only.** `BONE_ABIS="arm64-v8a x86_64"` is there for emulators, but Blood cannot build for Android on x86_64 yet
  ([its issue](https://github.com/anomalyco/blood/issues/335)). When Android ends the whole app, it starts fresh unless you saved your data.
- On the iPhone all rounded corners of a view share one radius. On Android letter spacing is for a whole text. Own fonts keep the weight of their file.
- **What an app may write can still change** between versions. It is version 0.3.0, and Blood itself is an early pre-alpha. Expect both to change.

## Credits

- [blood-native](https://github.com/erkamyaman/blood-native) by Erkam Yaman (MIT): the views, styles, springs, the search for changes and the test tools began there. It
  runs them inside React Native. If you have a React Native app already, use that one.
- [Blood](https://github.com/anomalyco/blood) by Anomaly: the language and its `audio` package. The look of this page follows the art direction of
  [blood-lang.org](https://blood-lang.org); the pictures are our own.
- [Anton](https://github.com/googlefonts/AntonFont) and [OpenMono](https://github.com/anomalyco/openmono) (SIL Open Font License 1.1) are the letters in the pictures.
- [wasm3](https://github.com/wasm3/wasm3) (MIT) runs updates. It is fetched when an app that takes updates is built, and is in no other app.

## Contributing

Bug reports, ideas and pull requests are welcome: [CONTRIBUTING.md](CONTRIBUTING.md) says how to build it and what to look out for. Found a security hole? Please tell it
[in private](SECURITY.md).

## Licence

Copyright (c) 2026 [tuancookiez-hub](https://github.com/tuancookiez-hub). Bone Native is open source under the [MIT License](LICENSE): use it, change it and sell it, also in closed programs. Your apps are yours, under any licence you like. What comes from others keeps its own licence: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

**Say where it comes from.** The licence asks you to keep the copyright notice in every copy, also when you take only a larger part of the code. A link to
[Bone Native](https://github.com/tuancookiez-hub/bone-native) where your users can see it is not required, but very welcome.

## Support

<a href="https://ko-fi.com/tuandev"><img src="https://raw.githubusercontent.com/tuancookiez-hub/.github/main/assets/kofi.png" width="640" alt="Buy me a coffee: scan the code or click to open ko-fi.com/tuandev"></a>
