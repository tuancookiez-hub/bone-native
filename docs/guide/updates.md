# Updates without a store

An app can bring its own code up to date: it asks your server, checks the signature, and starts anew into the new version.

Put `BoneUpdateURL` and `BoneUpdateKey` in `Info.plist`. An app asks with `v.updates`, as below.

On Android only, `BoneUpdateAuto` of `true` lets the framework ask by itself: when the app starts, when the person comes back, and every fifteen minutes while the app is in front. It loads the update at any time. With `BoneUpdateWhen` left out, or `quiet`, it starts into the update at the next cold start, or when the app has been out of sight for ten minutes and nothing plays or records. So whoever takes a photo or signs in in the browser finds the page as it was. `now` starts into it at once when it is here within three seconds of a question, at the start or while the app is used. One that takes longer waits for the next question, or as with `quiet`. Nobody who comes back after less than ten minutes, such as from the camera, is thrown out of the page by it. After that start, `v.env.playing` says whether sound was playing. With `now` that can be in the middle of a song, so an app with sound reads it once, to show the right button; it does not follow what happens later. A development build does not do this. While the app is out of sight it does not ask. Without `BoneUpdateAuto`, Android behaves as before: only `v.updates` asks. The iPhone does not ask by itself.

`v.updates` is for an app that wants to show what came of a question:

```blood
v.updates("update", bone.Updates { now: true, wait: 3.0 }) { move u => .Asked(u.what) }
```

The answer is `.Nothing`, `.Ready`, `.Late` or `.Failed`. With `now` the app starts into an update at once. Without it, the update waits for the next start, or for `cmds.use_update()`.

```sh
bone update keys                                          # once: makes your keys, and says what belongs into Info.plist
bone update publish ../updates --note "Larger buttons"    # builds, signs, and puts it into a folder
```

Any web server with https that shows this folder will do. Its address is `BoneUpdateURL`.

- The private key stays in `~/.bone/keys`. Whoever has it can put code into your app on every phone, and without it you can publish no more updates. Keep a copy in a safe place.
- An update cannot bring new pictures or fonts of the app's folder, another calculated sound, a permission, or a part of Bone Native that the installed app does not use.
- An update that breaks twice at the start ends by itself, and the last good one runs again.
- Both stores have rules about this. Read them before you rely on it.

## Keep the framework of each release

An update fits only an app that was built with the very same Bone Native. Both speak with each other in numbers that may mean something else in the next version, so an app turns away every update that was made with another one: nothing breaks, and nothing arrives.

So when you put a new version of the app into the stores, note which Bone Native it has, and keep that folder:

```sh
git -C ../bone-native tag shopping-1.2          # or note what `git -C ../bone-native rev-parse HEAD` says
```

To mend the app that people have, build the update with that one, and not with the newest:

```sh
git -C ../bone-native worktree add ../bone-native-1.2 shopping-1.2
../bone-native-1.2/bin/bone update publish ../updates --note "The list opens again"
```

- After you took a new Bone Native, first bring a new version of the app into the stores. From then on updates made with it reach the people who have that version. All others keep the update they have.
- `bone update publish` says so when the framework is another one than that of the update before.
- The same goes for the parts that the app uses, its `Bone...` keys in `Info.plist`, its folders `ios` and `android`, and its add-ons.

The [README](../../README.md#updates-without-a-store) has every detail, and [`examples/update`](../../examples/update/app.blood) is a whole app with it.
