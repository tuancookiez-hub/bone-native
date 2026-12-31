# Seeing changes, looking inside

```sh
bone dev
```

shows every save at once in what is running: a simulator, an emulator, an Android phone. The state stays as it is. A save that changes only comments or tests builds nothing. Pictures, fonts, `Info.plist` and add-ons need a new installation, which happens by itself.

Keys, each followed by Enter: `r` begins anew, `b` builds and installs again, `t` records, `q` ends.

None of what follows has run on a phone yet.

## A part that was left out

A finished app has only the parts of Bone Native that your code uses, and the build finds them by reading your code. It does not see everything, for example not what an add-on draws. Then nothing would happen on the screen, and nobody would say why. An app that runs with `bone dev` says so in its log, once for each part:

```
Bone Native: the app uses v.ripple, but that part was left out of the build, so it does nothing. Write it in the app's own code, or add RIPPLE to the list BoneParts in Info.plist.
```

```xml
<key>BoneParts</key><array><string>RIPPLE</string></array>
```

The log is `adb logcat -s bone` on Android and `xcrun simctl spawn booted log stream --process NAME` for a simulator. `cmds.log` writes there too.

## A real iPhone

```sh
bone dev phone
```

This needs a Mac, and `BONE_SIGN` and `BONE_PROFILE` for signing: see `python tools/live.py --help`. The first time the app is installed. After that new code comes as a module that runs in an interpreter, as with [updates without a store](updates.md), because iOS allows no machine code that came later. So on a real iPhone:

- After each change the app begins anew. What `v.keep_state` has kept is there again, see [Saving](saving.md).
- Your code runs slower than in the finished app. Judge speed only with a finished one.
- Sound that the app calculates stays as it was installed. `b` brings the new one.
- When your code uses a part of Bone Native for the first time, the app is installed again.

## In the browser, without a phone

```sh
bone dev --browser
```

shows the app on many phones side by side in the browser of this computer, from the iPhone 13 to the iPhone 18 Pro and some Android phones, each with its own size, edges and corners. It needs only Blood and Clang (on a Mac also `brew install llvm lld`), no Xcode and no Android SDK. The app is compiled to WebAssembly together with the framework's own drawing and layout, so rows, sizes, pages, sheets, tabs, long lists and gestures come from the same code as on the phones. The page only measures the letters and shows the boxes.

- **Compare** shows many phones, or one phone in light and dark, in five text sizes, in the languages of the app, or upright and turned.
- What you tap, type and scroll on one phone happens on all of them. In "Settings" you can turn that off, and put all of them where the large one is.
- One phone is large. Click a small one to change places. Dark, large letters, the language and turning are in "Settings" too.
- The mouse is a finger: press, hold, drag to scroll, swipe from the left edge to go back, pull down to refresh. Your keyboard types.
- A save shows the change, and the state stays. A mistake in the code shows over the page.
- Questions, menus, `cmds.save` and requests to the internet work. Everything else that only a phone can do waits under "Phone calls", once for all phones: type what the phone would answer, once or for always. News such as `place denied` can be sent from there too.

### Can it work on that phone?

The button **Check** in the browser answers that for the phones you see, and `bone check` answers the first two parts in the terminal, for all 24 models or with `--phone iphone-13` for one:

1. **The code:** it is compiled for iPhone and for Android. Neither a Mac nor the Android SDK is needed for that.
2. **What your app uses:** compared with what each phone has. An alarm needs iOS 26, for example, and an iPhone 13 may still have an older one. A missing reason for the camera in `Info.plist` is found too, because iOS ends an app for that.
3. **A run of the app:** on a hidden copy of each phone it presses, types and scrolls through the app like somebody who does not know it, with usual letters, with the largest ones, and turned. It says when the app stops and what was pressed before, and finds words that are cut off or outside the screen, buttons under the camera or on the line at the bottom, buttons that are too small, and those that a screen reader cannot name.

The run can do no harm: nothing is sent, saved or copied, and every question to the phone is answered with no. That also shows whether your app copes with a no. It cannot say anything about speed, sound, the camera or what only the system does. For that, look at a simulator or a phone.

What is different from a phone:

- The figures of the iPhones were measured by others on Apple's simulator. Those of Android phones are the maker's size, and their edges are partly a guess.
- The letters are not Apple's, which are allowed only on Apple's systems. A free font takes their place, with each letter as wide as Apple's, so lines break where they do on the phone. Android's own font is free and is the real one. An app's own fonts are the real ones too.
- Switches, sliders, wheels, calendars, questions, menus and the keyboard are drawn after pictures of the real ones, iOS 26.5 and Android 15. Older systems look different.
- How close it is can be measured: `python tools/match.py` compares 13 pages with a simulator and an emulator. On 1 January 2027 it gave 91 of 100 for an iPhone 17 and 90 for a Pixel, with every line breaking at the same place and all but a few views within two points. What is left is mostly the fine shape of the letters.
- Two fingers, sound, films, maps, web pages and the camera are not there. Views that come and go do so at once. Dates and money are written in the plain English way.
- A mistake in a function that nothing calls does not show, as with `bone dev`. `bone test` finds it.

This is a tool for you and no way to publish a web app: only this computer reaches the page, with a key in its address that is new each time, and nothing of it is in your app.

## On your phone, without installing: Bone Player

Bone Player is an app that you build once, from `examples/player`, and install as one of your own. Then it runs any app of the same Bone Native:

```sh
bone play
```

shows a code. In the player, scan it with an iPhone, or type it: Android has no reader for codes of its own. The player says which computer it is and what the app asks for that the player does not have, and runs it after a yes. After a save press **Run it again**. Three fingers at once on the screen lead back to the player, and so does closing it. `q` on the computer ends the session, and its code with it.

- Phone and computer must be in the same network, and the computer's firewall must allow it. An iPhone asks once whether the app may use the local network. For a simulator on the same Mac there is `bone play --here`.
- The code has a secret that is new each time and is never sent. The player takes only what is signed with it, keeps the app in memory alone, and forgets it. The way from the computer to the phone is not encrypted: somebody in the same network could read the module of your app, but not change it.
- Not there: add-ons, the shop, push, signing in, work in the background, live sound, links that open the app, and the app's own `assets`. `bone play --once` lists what your app lacks, without a phone.
- The player has one store for everything that it runs: what one app saves, the next one can read. Permissions belong to the player too.
- The code runs in an interpreter, as on a real iPhone with `bone dev phone`, so judge speed only with a finished app.
- When you change the framework, build the player again. It says so.

**Bone Player is not for the App Store.** Apple's rule 2.5.2 lets an app load code only to teach programming, and then the person must be able to see and change its source. Rule 4.7 allows small apps inside an app, but only such as HTML5 and JavaScript, and 4.7.2 gives them nothing of the phone without Apple's permission. (Read on 29 December 2026.) Never put `BonePlayer` into the Info.plist of an app for others.

None of the player has run on a phone yet. The way from `bone play` to the first drawing and a tap was tried on a PC.

## The inspector

`bone dev` shows an address at the start. In a browser on the same computer you see there:

- the tree of views, each with its size, its place and its style, and the path by which a test finds it
- the state, and the messages that `on` got
- for each drawing how long `draw`, comparing and changing the views took. A development build is slower than a finished one, so compare these numbers only with each other
- what the phone was asked for, and requests with their answer, time and length
- the memory of the app

Only this computer reaches the page, and only with the key in the address, which is new each time. Of requests it shows the names of the headers and never their values, no body, and nothing behind the `?` of an address. The state is shown as it is, so a password that lies in your `State` is to be seen there.

After new code on a real iPhone the views, sizes, styles and the memory go on. State, messages, times and recordings are then those of the installed code only; `b` brings them back.

## The phone's log

```blood
cmds.log("the server said $status")
```

| | |
|---|---|
| Android | `adb logcat -s bone` |
| iPhone | Xcode, or the app Console on a Mac: subsystem `bone` |
| Simulator | `xcrun simctl spawn booted log stream --predicate 'subsystem == "bone"'` |

Released apps write it too, and whoever has the phone at a computer can read it. So no passwords and nothing private.

A build of `bone dev` also writes down each `cmds.call` that did nothing, with its name: `The call lamp.on did nothing: this phone does not know it.` In a [test](tests.md) such a call fails. A released app says nothing about it.

## Recording a test

1. `r` begins the app anew, as every test does.
2. `t` begins the recording. Use the app. `t` again ends it.
3. `bone replay FILE` makes a test of it in `app_tests.blood`. `bone replay` alone lists the recordings, and `--show` only shows the test.

A recording is a text file in the folder `recordings` of the app, one step in each line:

```
clock 1767258000000 60
screen 390.0 844.0 iphone light 1.0
wait 1200
type "page/new" letters 4
tap "page/add"
answer "http" 200
```

What was typed is not in there, only how many letters. `tt` in the place of `t` records it. Passwords, codes and card numbers are never recorded, provided the field says so with `secure` or `purpose`. The answers of servers stay out too, and you write them into the test. The names of views are in there: when you name a row after a person, so is that person.

Fingers that draw, swipe a row aside or pinch are not recorded yet.

Without `bone replay` a test can also play a recording as it is: `t.play(text)`.

All of this exists only in a development build. A finished app has nothing in it that listens, measures or records.
