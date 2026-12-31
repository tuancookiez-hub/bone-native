# Add-ons

An add-on brings a feature of the phone that Bone Native does not have. This app has three, in its folder `addons`: [brightness](addons/brightness) in Blood
alone, which is the way we recommend, [battery](addons/battery) with a part in Swift and one in Java, and [counter](addons/counter), which makes a view.

## In an app

    bone add ../some/folder                   shows what it brings and asks. --yes for scripts
    bone add github:owner/repo@v1.0.0         the same, from GitHub. Also: github:owner/repo/folder@v1.0.0, or a whole commit after the @
    bone addons                               what the app has
    bone remove brightness

`addons/lock.json` keeps from where each came, the exact commit and the SHA-256 of its content. Put it and the folder `addons` into your repo. A build stops when
an add-on is not what it was. Nothing of an add-on runs while it is added, but in your app it can do whatever the app can: read it first.

```
cmds.ask_addon("brightness.set", "[0.8]")                             // in `on`

v.on_addon("brightness.set") { move r => .Dimmed(r) }                 // in `draw`: the answer
v.on_addon("battery.changed") { move r => .Battery(r) }               // news
v.ask_addon("power", "battery.get", "[]") { move r => .Battery(r) }   // asks once, when it first appears
```

`r` is a `bone.AddonReply`: `r.ok`, `r.text`, and `r.why` when it is not. `r.numbers()` and `r.texts()` read a list. A name that nobody knows is answered too, with
`ok` false. In a test nobody is asked, so you play the answer: `t.addon_answers("battery.get", "[0.8,true]")`, `t.addon_fails(name, why)`, and news with
`t.addon_says(name, text)`.

## Making one

`bone new-addon NAME` makes one that works, in Blood. `bone new-addon NAME --native` makes one with Swift and Java. It is a folder:

| | |
| --- | --- |
| `addon.json` | what it is and what it needs, see below |
| `*.blood` | its code, all in `namespace NAME`, with a `pub struct Addon` and `Addon.phone`, `Addon.droid` |
| `ios/` | Swift, Objective-C or C, if there is any, and `PrivacyInfo.xcprivacy` when the add-on takes data or makes calls that need a reason at Apple |
| `android/` | Java or Kotlin, and perhaps an `AndroidManifest.xml` with pages and services, and `keep.pro` |
| `libraries.lock` | the checksums of its libraries from Maven, written by `bone addon-libs FOLDER` |

```json
{
  "name": "scanner", "version": "1.0.0", "about": "Reads codes.", "license": "MIT",
  "iphone": {
    "min": "17.4",
    "keys": { "NSCameraUsageDescription": "The camera looks for a code." },
    "frameworks": ["VisionKit"],
    "rights": {},
    "class": "ScannerAddon"
  },
  "android": {
    "min": 28,
    "permissions": { "android.permission.CAMERA": "The camera looks for a code." },
    "libraries": ["com.google.zxing:core:3.5.3"],
    "class": "com.example.ScannerAddon"
  }
}
```

- Leave out `iphone` or `android` when it does nothing there. Whoever asks it there hears that.
- `keys` are what the app must have in its Info.plist. The build stops without them and says why. Each key and permission needs its reason.
- `class` is only for Swift, Objective-C, Java or Kotlin. That class answers instead of the Blood. What it looks like is in `battery`.
- `rights` are entitlements. The App ID at Apple must have them too.
- Android in Blood may also have `Addon.droid_heard` for listeners, other pages and permissions, and `Addon.droid_work` for another thread: `bone/addondroid.blood`.
  After a question to the person, `a.was_asked(heard)` says whether it was on the screen at all.
- A key or a permission may be a table instead of a sentence: `{ "why": "..", "optional": true }` for the iPhone when only a part of the add-on needs it, and
  `{ "why": "..", "with": "NSContactsUsageDescription" }` for Android, which asks for it only when the app's Info.plist has that key. `until` and `flags` go into the manifest.
- An app also sees the namespace of an add-on in Blood, so give it functions with types: `bone.addon_out()` writes the fields of a question or an answer, `bone.addon_in(text)`
  reads them in the same order, `bone.addon_one(text)` is an answer of one text only, and `bone.AddonMay` says what the person allows. [kits/contacts](../../kits/contacts) shows it.
- On the iPhone `Addon.phone_heard` hears what a block or a delegate sent with `bone.addon_tell_phone`, `Addon.phone_job` is another thread, and `Addon.phone_sight` tells when the
  app goes out of sight: `bone/addonphone.blood`. Android has `Addon.droid_job` and `Addon.droid_sight` too.
- `tellers` name abstract classes of Android that call the add-on back, without Java. [kits/speech](../../kits/speech) has one.
- Names that other languages call (`@c_fn`) begin with the add-on's name and `_`.
- An add-on does not reach the other parts of Bone Native, such as `v.fetch`; it speaks to the phone.

## A view

An add-on can also make a view of the phone, which then stands in the app's layout like any other:

```
v.own_view("many", "counter.stepper", "[${s.many},0,10]", bone.Style {}) { move n => .Counted(n) }
```

The app names it, gives it a list of values, and hears what it says: `n` is `bone.OwnNews.Says { text }`, or `.Failed { why }` when nobody makes such a view.
A side that the style leaves open is as large as the view likes. In a test, `t.own_says("many", "[4]")` plays the view.

In Blood the add-on has `Addon.phone_view` and `Addon.droid_view`. Both are asked three things: `.Make` gives back a new view, `.Update` brings new values, and `.Drop`
comes before the view goes. `bone.own_say(ask.id, text)` on the iPhone and `a.own_say(ask.id, text)` on Android tell the app something, and the text `~size` asks for a
new layout. [counter](addons/counter/counter.blood) does all of it in a hundred lines. In Swift and Java the class has `makeView`, `updateView` and perhaps `dropView`: see the heads of
`bone/own_view_phone.blood` and `bone/own_view_droid.blood`. An add-on that only makes views needs no `phone`, `droid` or `ask`.

An app can keep such an add-on for itself. Put its folder into `addons` and say `bone add addons/NAME`.

## Rarer things

Each is used by a kit and explained at the top of `tools/addon_more.py`:

- `android/res/`: layouts, pictures and other resources of Android. Their names begin with the add-on's name and `_`.
- `"closed": ["Fence"]` under `android`: receivers that Android calls also while the app is closed. `Addon.droid_closed` does their work, without a page and without
  what the add-on remembers: `bone/addonmore_droid.blood`. `Addon.droid_intent` hears what calls the open page. [kits/away](../../kits/away) has both phones' side of it.
- `Addon.phone_start` runs whenever iOS begins the app, perhaps without a page: `bone/addonmore_phone.blood`.
- `ios/extension/*.swift` becomes a program beside the app, and `ios/shared/*.swift` goes into both. [kits/widgets](../../kits/widgets) has them.
- The same in Blood: `ios/extension/*.blood` in the namespace `NAME_extension`, with a small `.c` that makes its class in time, and `ios/extension/Info.plist`, which says what kind of extension
  it is. [kits/receive](../../kits/receive) has them.
- `each`: parts that are there once for each entry of a list in the app, as in [kits/siri](../../kits/siri).

Not there yet: Swift packages, and files beside the code. An update without a store (`v.updates`) can ask the add-ons that the app
was built with, but cannot bring or change one.
