# away

The place while the app is closed: areas that the phone enters and leaves, and rough movement. The phone itself watches, with what it knows from the net anyway,
so this costs little of the battery. In Blood alone, for the iPhone and Android. Nothing leaves the phone: the kit sends no place anywhere.

    bone add github:tuancookiez-hub/bone-native/kits/away@vX.Y.Z

## Permissions, and why

| | |
| --- | --- |
| iPhone | `NSLocationWhenInUseUsageDescription` and `NSLocationAlwaysAndWhenInUseUsageDescription` in your Info.plist: two sentences that iOS shows |
| Android | `ACCESS_FINE_LOCATION`, `ACCESS_COARSE_LOCATION`, and from Android 10 on `ACCESS_BACKGROUND_LOCATION`. `RECEIVE_BOOT_COMPLETED`, because Android forgets the areas when the phone starts again |

Both phones ask in two steps: first for the place while the app is open, then for always. `ask` asks for the next one. The phones ask each only once or twice; after
that only the settings change it (`cmds.open_settings()`).

### What the stores want

**On a page of your own, before the second `ask`,** say it plainly. Google Play refuses an app without this, and wants the words "location" and "closed" or "not in use":

> *My App* uses your location to remind you when you come home, even when the app is closed or not in use. Your location stays on this phone.

With a button that goes on and one that does not. **In the Play Console** fill in the declaration for location in the background: what for, and a short film of
that page and of the phone's question. **For Apple** the two sentences must say what the app does with the place ("Reminds you when you come home, also while the
app is closed"), not only that it needs it. If your app sends the place somewhere itself, all this must say so, and the privacy facts in both stores too.

## A whole sample

```blood
namespace app

pub struct State { said: str = "Not asked yet", may: bone.AddonMay = .Ask }

pub enum Msg { Next, Back, Away(away.News) }

pub fn on(mut s: State, move msg: Msg, mut cmds: bone.Cmds<Msg>) {
    match move msg {
        .Next => {
            if s.may == .Yes {
                away.watch(mut cmds, [away.Area { id: "home", lat: 1.2834, lon: 103.8607, metres: 200.0, entered: "Welcome home" }])
            } else { away.ask(mut cmds) }
        }
        // The app is open again.
        .Back => away.missed(mut cmds)
        .Away(.May(m)) => s.may = m
        .Away(.Watches(n)) => s.said = "Watches $n areas"
        .Away(.Happened(e)) => s.said = if e.what == .Entered { "At ${e.id}" } else { "Away from ${e.id}" }
        .Away(.Missed(list)) => { if list.len() > 0 { s.said = "${list.len()} times while the app was closed" } }
        .Away(.Moves(_)) => {}
        .Away(.Failed { what, why }) => s.said = "$what: $why"
    }
}

pub fn draw(s: State, mut v: bone.View<Msg>) {
    away.on_news(mut v) { move n => .Away(n) }
    v.on_return(.Back)
    v.col("page", bone.Style { flex: 1.0, gap: 16.0, padding: 40.0, justify: .Center }) { mut v =>
        v.text("said", s.said, bone.Style {})
        if s.may == .Partly { v.text("why", "This app uses your location to welcome you at home, even when it is closed or not in use. Your location stays on this phone.", bone.Style {}) }
        v.button("next", if s.may == .Yes { "Watch my home" } else { "Go on" }, .Next, bone.Style { padding: 12.0 })
    }
}

/// This app is silent.
pub struct Sound {}
pub fn Sound.new() -> Sound { Sound {} }
pub fn Sound.step(mut s: Sound, knobs: [f32; 64]) -> (f32, f32) { (0.0, 0.0) }
```

| Call | Answer in `on_news` |
| --- | --- |
| `look`, `ask` | `May`: `.Yes` is always, `.Partly` only while the app is open |
| `watch(mut cmds, areas)` | `Watches`, then `Happened` with `Entered` or `Left`. It replaces the areas of before |
| `moves(mut cmds, on)` | `Moves`, then `Happened` with `Moved` |
| `missed` | `Missed`: what happened while the app was closed, once |

**Your app does not run while it is closed.** What happens then is written down for `missed`. An area may bring a notification at that moment with its texts
`entered` and `left`; for this your app needs `BoneNotify` in its Info.plist and the person's yes to notifications.

## What a phone lacks

- Both are slow on purpose: a crossing is often told some minutes late, and areas below 100 metres are hit and miss.
- **iPhone:** when the person ends the app by hand in the list of apps, iOS still begins it for areas. With `.Partly` nothing is told while the app is closed.
- **Android:** this is Android's own watching (`addProximityAlert`), not the one of Google Play services, which would need a library. It tells while the phone is awake.
  Newer Androids look for the place only every 30 minutes for this, also while the app is open, unless another app asks for the place meanwhile. `watch` itself looks once, at once. Somebody who drives through a small area can be missed. An app that was stopped in the
  settings hears nothing until it is opened again; some makers do the same to apps that are wiped away.
- Not here: following the exact way while the app is closed.
