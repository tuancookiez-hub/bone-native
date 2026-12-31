# How Bone Native is built

For people who want to change the framework. To make an app, read the [guide](guide/README.md) instead.

## The idea in five sentences

An app is a state and two functions: `draw(state, view)` says what is on the screen, and `on(state, message, cmds)` changes the state.
After each message the framework draws the whole page again as a tree, compares it with the tree before, and gives the phone only the differences.
The phone shows them with its own views: `UIView` on the iPhone, `android.view.View` on Android.
Everything up to the list of differences is the same code for both phones and runs in tests without a phone.
Only the last step exists twice.

## Core and kits

- **The core** is `bone/`: what most apps need. Its parts are compiled in only when an app uses them, see [below](#parts-that-an-app-does-not-use).
- **A kit** is what few apps need, such as contacts or Bluetooth: an add-on that we make ourselves, in `kits/NAME/`. `bone add` copies it into the app. It reaches the framework only through `cmds.ask_addon`, `v.on_addon` and `v.own_view`, as an add-on of anybody else does. [`kits/README.md`](../kits/README.md) says how to make one.
- **Pure Blood in the core.** Swift, Java or Kotlin only in a kit, and only where the phone offers no other way.

Not sure where something belongs? If most apps would not miss it, or a store would ask why the app wants it, it is a kit.

## Layers

An arrow means "uses". Nothing in the shared part should need to know a phone.

```mermaid
flowchart TD
  door["Front doors<br/>entry/entry.blood (iPhone)<br/>droid/droid.blood (Android)"]
  app["The app: State, Msg, draw, on"]
  api["What an app calls<br/>view.blood, cmds.blood, style.blood,<br/>list_rows.blood, nav.blood, ..."]
  hosts["The two hosts<br/>host.blood, hostphone.blood, morephone.blood<br/>droid.blood, droidphone.blood, moredroid.blood"]
  run["Runtime: news, touches, timers, messages<br/>runtime.blood"]
  tree["Tree and comparing<br/>tree.blood, id.blood"]
  wire["Lists of numbers<br/>wire.blood, cut.blood, names.blood"]
  lay["Layout<br/>layout.blood"]
  calls["Calls of the phone<br/>kit.blood (Objective-C), java.blood (JNI)"]
  phone["UIKit / Android"]
  door --> app
  door --> hosts
  app --> api
  hosts --> run
  hosts --> lay
  hosts --> calls
  run --> api
  run --> tree
  run --> wire
  api --> tree
  lay --> tree
  calls --> phone
```

The host owns the `Runtime` and passes the app's `draw` and `on` along in each step, so the runtime never names the app. `layout.blood` asks for the size of a text through the service `Ruler`; each host has its own answer (`PhoneRuler`, `DroidRuler`), and a test brings a third.

## From a touch to a changed pixel

The iPhone is shown. Android does the same from `bone_heard` in `droid/droid.blood` on.

```mermaid
sequenceDiagram
  participant P as UIKit
  participant D as entry.blood
  participant H as host.blood
  participant R as runtime.blood
  participant A as the app
  P->>D: touchesEnded (bone_lift)
  D->>D: takes the app out of its box (heard)
  D->>H: Host.event(AT_LIFT)
  H->>R: Runtime.step with E_TOUCH_END as numbers (Wire)
  R->>R: touch_end: which button, was the finger still on it
  R->>A: on(state, message, cmds)
  R->>A: draw(state, view): the whole page as a new tree
  R->>R: reconcile (tree.blood): what is different
  R-->>H: orders in out.words: OP_PROPS, OP_CREATE, OP_ROOT, ...
  H->>H: Cut.change reads them, dress_all styles and lays out
  H->>P: new frames, colors and texts in one CATransaction
  D->>D: puts the app back
```

- **When the finger comes down**, `touch_start` marks the button as pressed and draws once more. Inside a page that scrolls it waits 70 ms first (`HOLD_DELAY`), because it may become a scroll.
- **Layout runs only when a size may have changed.** `change_of` in `cut.blood` sorts each change into moves, paint, inside or rest. Only the last lays the page out again.
- **Up to eight turns:** what the phone answers while the orders are carried out (`h.replies`) goes back in at once (`Host.send`).
- **A crash report** (`HAS_CRASH`): the front doors then send each event through a guard. A fault of Blood in it is written down, and the app ends. See `crash.blood`.
- **News that carry a value,** such as a typed text, reach the app by running `draw` once without showing it (`Runtime.ask_view`). The view that asked for the news answers with a message. So `draw` must have no effects of its own.

## What is not done again

Drawing the whole page after each message is simple, and it would be slow for large pages. These keep it small:

| | What it saves | Where |
|---|---|---|
| Long lists | only the rows near the screen are drawn at all | `list.blood`, `list_rows.blood`, `grid.blood` |
| Parts that are kept | `v.keep_drawn(key, value)`: while the value is the same, the app's code for this part is not run, and its views are taken over | `kept.blood` |
| Boxes without a look (off, see `speed.blood`) | a box that only arranges others gets no view of the phone | `flat.blood` |
| Views used again (off, see `speed.blood`) | what a list gives up waits, at most 40 of each kind, and becomes the next row. Only plain boxes and texts. An attribute that `reuse.blood` does not know keeps a view out, so a new one is safe by itself | `reuse.blood`, `reuse_phone.blood`, `reuse_droid.blood` |
| Movements | `v.glide` and its like: the phone moves the view alone, and the app draws nothing meanwhile | `glide.blood` |

`speed.blood` has a constant for each of the general ones, so that it can be measured with and without.

## Who owns what

| What | Who holds it | Until |
|---|---|---|
| The state | `Runtime`, inside the host, inside one box (`std.hot`) | the process ends |
| The box | a front door takes it out for one event and puts it back | it is out only while the app works |
| A view of the phone | `h.pieces[slot]` (iPhone), `h.parts[slot]` (Android) | `OP_DROP`; then `Host.drop` releases it |
| The number of a view (slot) | `Slots` in `tree.blood`; free ones are used again | the view is gone |
| Java objects that outlive one call | `d.hold`, given back with `d.let_go` | someone lets go |
| Java objects within one call | the frame between `d.frame()` and `d.end_frame()` | the call ends |

Android may close the page and keep the process. The state then lives on, and all views are made anew (`DroidHost.again`).

## Threads

- **Main thread:** all of the app's code, the comparing, the layout, and every change of a view.
- **Other threads:** internet, files, the database, picture decoding, secrets. They never touch the app. They bring the result back as news (`Kit.on_main`, `Droid.later`).
- **Heavy work of the app** (`v.work`, `cmds.work`): the app's function `work`, at most two at once, see `heavy.blood`. It sees nothing of the state. A text goes in, and a text comes back as news.
- **Without a page:** `away`, after a refresh while the app was closed, see `away.blood`. There is no state then, only what was saved.
- **The audio thread** runs `app.Sound`. It takes no lock that the screen could hold, and asks for no memory.

While the app works on one event its box is empty. Another event that comes in between is dropped, except where the code sends it again (`again_later`). If yours comes only once, send it again.

## Parts that an app does not use

`tools/names.py` reads the app's code and its `Info.plist` before each build and writes `bone/parts.blood`, a list of `HAS_...` constants. Code behind a false one is left out. Each new part needs a line there, and an `if HAS_...` at each place that calls it.

- The tool leaves out comments, and finds a field as `Style { glow: 4.0 }`, `s.glow = 4.0` and `Style { glow }`. For a new field use its function `field`.
- It cannot see everything. A development build (`DEVELOPS`) therefore says in the log when an app uses a part that is out: add a line to one of the two lists in `left_out.blood`.
- `BoneParts` in an app's `Info.plist` switches parts on by hand.

## Updates without a store

An update is the app's own code and the `Runtime` as WebAssembly. The installed app runs it in an interpreter (`ota/wasm3.c`), and keeps its own hosts, layout and sound. The module can calculate and nothing else.

- `ota_ship.blood` decides which update is good: signature, app, number, SHA-256. It goes back to the last good one after a failure. On Android, `BoneUpdateAuto` lets the host ask by itself while the app is in front. The iPhone asks only when the app calls `v.updates`.
- `ota_wire.blood` is the format. Every number that comes back is checked.
- `ota_run.blood` starts, stops and replaces it.
- `tools/ota/mark.py` makes a fingerprint of the framework, the switched-on parts and the add-ons. App and update must have the same one, so the two sides never speak different versions.

## Where do I change ...?

| I want to | Look in |
|---|---|
| add something that apps write | the file of that topic, such as `menu.blood`; common ones in `view.blood`, `cmds.blood` |
| change how it looks on one phone | the same name with `phone` or `droid`: `menuphone.blood`, `menudroid.blood` |
| add a call of the phone | `kit.blood` or `java.blood`, or the part's own file; then run `python tools/names.py` |
| let an app ask the phone for something | `c.call("module", "method", args)`, answered in `morephone.blood` **and** `moredroid.blood` |
| change touches, timers, messages | `runtime.blood`; dragging and swiping in `moves*.blood` |
| change comparing or layout | `tree.blood`, `layout.blood`; both have tests that need no phone |
| add an answer for tests | `testing.blood` |

Which file is for what, by its name: see [CONTRIBUTING.md](../CONTRIBUTING.md#which-file-is-for-what).

## Numbers

Much here goes by number: the views (`V_`), their attributes (`K_`), events (`EV_`), orders (`OP_`), questions to `draw` (`P_`), the bits of a node (`F_`, `M_`), Java methods (`at:`), the words of the app's memory on Android (`D_`) and the news there (`AT_`). Two parts with the same number would compile, and one would do what the other should.

So `tools/names.py` looks before each build, with `tools/numbers_twice.py`, and ends with the names of both:

```sh
python tools/numbers_twice.py        # looks
python tools/numbers_twice.py free   # what is still free
```

- Two that are meant to be the same say so: `priv const AT_PICKED: u32 = 100  // the same as AT_PICK_FIRST`.
- A `D_` that begins a list says how long it is: `pub const D_ROLES: u64 = 4043  // 21 words`.
- News on Android that arrive on another thread end in 90 to 99, see `for_thread`.

## What the tests do not see

`*_tests.blood` test the shared part against a pretend phone (`Mirror` in `testing.blood`). They cannot see a mistake in a host. For that there are two others:

- [`examples/check`](../examples/check/README.md), an app that checks itself: `bash tools/check_phone.sh ios` or `android` runs it on a simulator or an emulator, does what it asks for, and prints what is not right. **A new call or view gets a step there.**
- `film.yml` runs a few examples on both and keeps films. A person has to look at them.
