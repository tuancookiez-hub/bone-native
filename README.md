<h1 align="center">
<picture>
  <source media="(prefers-reduced-motion: reduce) and (max-width: 640px)" srcset="docs/assets/banner-mobile.png">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/assets/banner.png">
  <source media="(max-width: 640px)" srcset="docs/assets/banner-mobile.webp">
  <img src="docs/assets/banner.webp" width="100%" alt="Bone Native. iPhone apps, Blood to the bone, nothing in between. The name is built from bones, with a skull for the O. Beside it, bones fall into a phone and become its screen: a title, a button, a slider.">
</picture>
</h1>

**Bone Native makes iPhone apps in the [Blood](https://blood-lang.org) language.** You describe the screen, it keeps real iOS views in step with it. Blood
calls the iPhone directly: an app has no JavaScript, no Swift and no Xcode project.

**The same screen is 0.34 MB here, 11.7 MB in React Native and 14.2 MB in Flutter.** Apple's own SwiftUI [is smaller still](#how-small-how-fast).

Early work: it runs in the iPhone simulator, and [cannot go to the App Store yet](#limits). An independent project, not affiliated with the Blood team.

[Size and speed](#how-small-how-fast) · [An app](#an-app) · [Build it](#build-it) · [What works](#what-works) · [How it works](#how-it-works) · [Limits](#limits) · [Credits](#credits)

## How small, how fast

<picture>
  <source media="(max-width: 640px)" srcset="docs/assets/size-mobile.png">
  <img src="docs/assets/size.png" width="100%" alt="Bar chart of app sizes, smaller is better. Bone Native 0.34 megabytes, React Native 11.7, Flutter 14.2, SwiftUI 0.12.">
</picture>

<!-- The numbers are here, in the text at the top and in docs/art/numbers.blood. Change all three, then draw size again. -->

| The same screen | Bone Native | React Native | Flutter | SwiftUI |
|---|---|---|---|---|
| App on the iPhone | 0.34 MB | 11.7 MB | 14.2 MB | **0.12 MB** |
| The same, zipped | 0.15 MB | 4.6 MB | 6.1 MB | **0.02 MB** |
| Memory | **12 MB** | 16 MB | - | 17 MB |
| Start to first picture | 0.37 s | 0.40 s | - | 0.45 s |

- **Size is the clear win** over React Native and Flutter. Both put their own engine into every app, and React Native a JavaScript engine too.
- **SwiftUI wins on size,** because its engine is already part of iOS. If you only need an iPhone app and like Swift, take it.
- **Starting is about equal.** The single runs overlap, so the small lead means little.

<details>
<summary><b>How this was measured</b></summary>

- **The screen** is the rain app below: texts, a round button, a slider and four chips. Ours also calculates its rain sound, the others are silent.
  Their code is in [`bench/same-screen`](bench/same-screen).
- **Versions:** Blood 0.0.22, React Native 0.89.1 without add-ons, Flutter 3.50.4, Xcode 27.0 RC.
- **Size:** release builds for a real iPhone, without debug names and icon. Ours and SwiftUI are compiled for size, the other two with their usual
  release settings. The App Store packs apps a little differently.
- **Memory and start** come from the iOS 27 simulator on a cloud Mac, not from an iPhone. Memory is the middle of seven runs, start of ten, in turns.
  Start is what iOS itself logs; the runs went from 0.32 to 0.43 s here, 0.33 to 0.86 s in React Native and 0.35 to 0.91 s in SwiftUI.
- **Start** was measured with an earlier build of ours, before it shrank from 0.52 MB. Size and memory are from the present one.
- **Flutter** has no release builds for the simulator, so it has no numbers there.
- The counter below is 0.31 MB, so most of the size is there from the start. How size grows in a large app has not been measured.

</details>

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

There is nothing to keep in step by hand. After each message `draw` runs again, and only what changed reaches the screen.

The picture is [`examples/rain`](examples/rain/app.blood), rain to fall asleep to. It holds no recording: [`rain.blood`](examples/rain/rain.blood)
calculates every drop while you listen. That is why a sound app fits in a third of a megabyte.

Apps can be tested without a phone:

```blood
test "a tap counts" {
    let t = bone.Test.open<State, Msg>(State {}, draw, on)
    t.tap("page/add")
    t.tap("page/add")
    assert t.text("page/count") == "2"
}
```

## Build it

You need a Mac with Xcode, and Blood 0.0.22 from its [releases](https://github.com/anomalyco/blood/releases).

```sh
git clone https://github.com/tuancookiez-hub/bone-native.git
cd bone-native
tools/iphone.sh sim examples/rain                          # makes build/sim/Rain.app
xcrun simctl boot "iPhone 17"                              # any simulator you have
open -a Simulator
xcrun simctl install booted build/sim/Rain.app
xcrun simctl launch booted app.tuandev.bonerain
```

**Your own app:** copy `examples/hello`, change the names in its `Info.plist`, and give the new folder to `tools/iphone.sh`.

`tools/iphone.sh phone examples/rain` builds for a real iPhone. To install that, sign it with your own Apple certificate.

`blood check` and `blood test` also work on Windows and Linux. Only the last step needs the Mac.

## What works

<!-- When something from "Not yet" works, move it up into a row. -->

| Part | Today |
|---|---|
| Layout | Flexbox with the rules of React Native: rows, columns, gaps, wrapping, shares, absolute places |
| Views | Text, buttons, sliders, switches, spinners, scrolling |
| Look | Colours, gradients, borders, round corners, shadows, turning and scaling, light and dark |
| Movement | Springs, and buttons that give way under the finger |
| Sound | Made by the app itself, on the audio thread |
| Phone | Haptics, timers, saving small things |
| Tests | Tap, slide, type and wait, without a phone |
| **Not yet** | Text fields, pictures, drawings, the network, swiping back, Android |

A robot has tapped through both examples in the simulator and dragged the slider. Scrolling, switches, haptics, saving, the sleep timer on a phone and sound
from a speaker are built but **not tried on a device or simulator yet**.

## How it works

<picture>
  <source media="(prefers-reduced-motion: reduce) and (max-width: 640px)" srcset="docs/assets/how-mobile.png">
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/assets/how.png">
  <source media="(max-width: 640px)" srcset="docs/assets/how-mobile.webp">
  <img src="docs/assets/how.webp" width="100%" alt="Diagram. You write app.blood. Bone Native finds only what is new, lays it out with flexbox written in Blood, and changes real iOS views through UIKit. A tap, a slide or a timer goes back to your app.">
</picture>

- **Your app is one program,** compiled by Blood for the iPhone. Nothing is interpreted and there is no bridge between two languages.
- **It talks to UIKit itself.** Blood can send Objective-C messages, and [`kit.blood`](bone/kit.blood) lists every one that is used.
- **What you see are iOS's own views,** so sliders and texts look and feel like in any other app.
- **Sound has a thread of its own.** The screen passes it 16 numbers and never makes it wait.

| Folder | What is in it |
|---|---|
| `bone` | The framework. `layout`, `kit`, `host`, `sound` and `start` are the iPhone side |
| `entry` | The functions that iOS calls, the same for every app |
| `examples` | A counter and the rain app |
| `bench` | The same screen in other frameworks, the measuring scripts and the robot |
| `docs/art` | The pictures of this page, made with [bloodyframes](https://github.com/tuancookiez-hub/bloodyframes) |

Apps are built for size. If yours calculates a lot, `BONE_OPT=3 tools/iphone.sh …` makes it faster and larger.

After adding a call to `kit.blood`, run `python tools/names.py`: Blood wants every outside name listed.

## Limits

- **No App Store yet.** Programs from Blood 0.0.22 use two private Apple calls (`___ulock_wait`, `___ulock_wake`), which Apple can refuse. This has to change in Blood.
- **It has not run on a real iPhone,** only in the simulator. The build for one works.
- It is version 0.1.0, and Blood itself is an early pre-alpha. Expect both to change.
- iOS 17 or newer, iPhone only.

## Credits

- [blood-native](https://github.com/erkamyaman/blood-native) by Erkam Yaman (MIT): the views, styles, springs, the search for changes and the test tools began there. It
  runs them inside React Native, for iPhone and Android. If you have a React Native app already, use that one.
- [Blood](https://github.com/anomalyco/blood) by Anomaly: the language and its `audio` package. The look of this page follows the art direction of
  [blood-lang.org](https://blood-lang.org); the pictures are our own.
- [Anton](https://github.com/googlefonts/AntonFont) and [OpenMono](https://github.com/anomalyco/openmono) (SIL Open Font License 1.1) are the letters in the pictures.

Bone Native is MIT licensed. See [LICENSE](LICENSE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
