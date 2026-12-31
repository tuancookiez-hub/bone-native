# Building and publishing

Run these in the app's folder:

```sh
bone doctor                    # what this computer lacks
bone dev                       # shows every change at once
bone test                      # the tests, without a phone
bone build android             # an .apk
bone build android --bundle    # an .aab for Google Play, signed with your key
bone build ios                 # on a Mac: for the simulator
bone build ios --phone         # on a Mac: for a real iPhone
```

`bone` is in the folder `bin` of Bone Native. What each phone's tools are, and where they come from, is in the [README](../../README.md#build-it).

At its end `bone build` says how long its large steps took, how large the app is and what its largest files are, so that you see when one of them grows. The numbers of an `.apk` and an `.aab` are those of the packed files, those of an iPhone app as it is installed. `python tools/weight.py show FILE` says the sizes of an app that is there already.

### Android apps on Windows

`bone build android` works in Windows itself, without WSL. It has built `examples/hello` on one of GitHub's Windows machines, and nobody has used it day by day yet. If something stops, please tell us where.

`bone doctor` finds what is in the usual places and names the rest:

| | |
|---|---|
| the Android SDK, with build tools and one platform | from Android Studio, or `ANDROID_HOME` |
| the NDK, the one for Windows | in the SDK's folder `ndk`, or `ANDROID_NDK_HOME`. Best in a path without spaces |
| Java 11 or later | Android Studio's own, a JDK in `Program Files` or `.jdks`, or `JAVA_HOME` |
| Clang and Visual Studio Build Tools with C++ | two small programs of the build run on the PC itself |
| Git for Windows | its bash runs the build |
| Blood | on the PATH, where its installer puts it, or `BLOOD` |

An SDK that was copied from WSL or a Mac does not do, because its programs are for that system.

### A new version of Bone Native

`bone move` shows what a newer one changes for your app, tries it, and can go back: see [New versions](new-versions.md).

### A new version of Blood

Blood still changes from version to version, and each Bone Native is made with one of them. After you took a new Bone Native:

```sh
bone upgrade --show     # which Blood is here, which one is wanted, and what it would change in the app
bone upgrade            # the same, and changes it after a yes
bone test
```

It corrects names that only became others, from the lists that come with Blood itself. What needs a thought it only names, with the file and the line. It does not install Blood. Commit your app first, then you can see and undo everything.

## `Info.plist`

It is the app's card for both phones:

| Key | |
|---|---|
| `CFBundleName`, `CFBundleDisplayName` | the name below the icon |
| `CFBundleIdentifier` | the id in the stores, such as `com.example.shopping`. It cannot change after the first release |
| `CFBundleShortVersionString` | the version that people see in the App Store, such as `1.2`. The number of the build is made by `tools/testflight.sh` |
| `BoneNoBackup` | keeps the data out of the person's backup, see [Saving](saving.md#no-backup) |
| `BoneParts` | parts that the build does not see in your code, see [Seeing changes](developing.md#a-part-that-was-left-out) |
| `Bone...` | switches parts on, see [The phone's features](phone.md) |

`bone publish` checks the app before you send it, and `bone publish ios` and `bone publish android` send it to a test in the stores: see [Into the stores](publishing.md). Below is what lies behind them.

## The App Store

You need a Mac, an Apple developer account, an entry for the app in App Store Connect, and an API key from there with the role Admin.

```sh
TEAM=.. ASC_KEY_ID=.. ASC_ISSUER_ID=.. tools/testflight.sh ../shopping
```

This builds the app, signs it and sends it to TestFlight. In App Store Connect you then write the description, add pictures and send it to review. Dozewave went into the App Store with Bone Native.

### Apple's privacy file

The build writes `PrivacyInfo.xcprivacy` into the app by itself. It looks into the finished program for the calls that Apple wants a reason for, such as saved settings and the dates of files, and gives the reason that is true for Bone Native. A part that your app does not use is not in there.

Two things only you can know. Which data you take from people, for example when they sign in at your server:

```xml
<key>BoneCollects</key><dict>
  <key>EmailAddress</key><dict>
    <key>for</key><array><string>AppFunctionality</string></array>
    <key>linked</key><true/>
  </dict>
</dict>
```

The names are Apple's [kinds of data](https://developer.apple.com/documentation/bundleresources/app-privacy-configuration/nsprivacycollecteddatatypes/nsprivacycollecteddatatype) and [purposes](https://developer.apple.com/documentation/bundleresources/app-privacy-configuration/nsprivacycollecteddatatypes/nsprivacycollecteddatatypepurposes) without their long beginning, and a wrong one stops the build. `linked` says whether you can tell whose data it is. Data that is used for tracking also has `tracking`, and `BoneTracks` then lists the addresses it goes to. Bone Native itself collects nothing.

And why the app asks for free space or for the keyboards, if it does: put Apple's code into `BoneReasons`, a list. The build says when one is missing, and `tools/testflight.sh` stops then.

An add-on brings its own in `ios/PrivacyInfo.xcprivacy`, and `bone add` shows which data it takes. Whoever has such a file already can put it beside `Info.plist`: both become one. The questions about privacy in App Store Connect you answer yourself.

## Google Play

Google Play takes new apps as a bundle, an `.aab`. Make a key of your own once and keep it in a safe place, for every later version needs the same one:

```sh
keytool -genkeypair -keystore my.keystore -alias mine -keyalg RSA -keysize 4096 -validity 10000
```

Then name it when you build. `read -s` asks for the password without showing it:

```sh
read -s BONE_KEY_PASS; export BONE_KEY_PASS
BONE_KEY=my.keystore bone build android --bundle
```

The file is `build/android/NAME.aab` in Bone Native's folder, with the same content as the `.apk`. You upload it yourself in the Play Console, or with `bone publish android`: the build sends nothing and makes no key. When the file has several keys, `BONE_KEY_ALIAS` says which.

- It needs a whole JDK, not only a Java that runs programs, for its `jarsigner`.
- Google's `bundletool` puts the bundle together. The first time it is fetched, 32 MB, and checked against a fixed checksum.
- All languages stay in the app, so that a person can choose another one than the phone's.
- A bundle cannot be installed. To try the app on a phone, build the `.apk`: the same command without `--bundle`. Without `BONE_KEY` that one is signed with a test key, which no store takes.

No app made with Bone Native has been through Google Play yet.

The version comes from `Info.plist`, as on the iPhone. Raise `CFBundleVersion` each time: Android takes an update only when that number is higher. `1.2.3` counts as 1002003, so stay with one way of writing it.

## Smaller or faster

Apps are built for size. If yours calculates a lot, put `BONE_OPT=3` before the command: it gets faster and larger.

## When the app stopped

A mistake such as reading past the end of a list stops your code. The app then ends, on both phones, and does not stay on the screen as if it were frozen. The reason is in the phone's log, with the file and the line:

```
The app has stopped. trap: bounds_check in app:app.on at app.blood:41: index 9 out of bounds for len 2
```

- **iPhone:** in Xcode or the app Console on a Mac, under the subsystem `bone`. For a simulator: `xcrun simctl spawn booted log stream --predicate 'subsystem == "bone"'`
- **Android:** `adb logcat -s bone`

Under `bone dev` the app stays, shows the reason over the page, and goes on with the next code that you save. A [screen inside another app](inside.md) closes, and does not end the other app.

To hear of it in the app too:

```blood
v.on_crash({ move c => .Crashed(c) })
```

With this line in `draw`, before `v.on_news`, the app hears at its next start what ended it the last time. `c.report()` is the whole report as a text, and `c.kind` is `.Stop` (your own Blood code), `.Signal` or `.Exception`.

- Nothing is sent by itself. Show it, or let it come to you: see [After the launch](after-launch.md).
- What the person typed is not in it, and the reason of an exception is left out for that.
- The line only keeps the report. The app ends with or without it.
- It does not see when the phone itself ended the app, for example for want of memory.
