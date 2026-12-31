# New versions of Bone Native

```sh
bone move            # which versions there are, and what the newer ones change for this app
bone move 0.2.0      # tries the app with that one, and takes it there when all is well
bone move back       # returns to the one before
```

Commit your app first, then you can see what was changed.

## What happens

`bone move 0.2.0`

1. gets the release from GitHub and puts it beside the Bone Native that you have, as `bone-native-0.2.0`. A package whose checksum is not the published one is thrown away. `--into FOLDER` takes another place, on the same drive as the app
2. runs that version's `bone check` and your app's tests
3. points the app at it, and only when both went well. Otherwise the app stays exactly as it was, and you see what did not fit

Your code is never changed. What changes is the path in `package.blood`, the paths in `AGENTS.md`, and the file `bone.version`, in which the app remembers its version and those before it. Keep that file in the app's git.

The old version stays where it is, so `bone move back` needs neither the internet nor a test. If you deleted the folder, it is fetched again.

Each version has its own command, in its folder `bin`. After a move put that one on your PATH; `bone move` says which it is. If you forget it, every command says in one line that the app belongs to another version, and goes on.

## When something does not fit

- **A name has become another one:** run the new version's `bone upgrade`, see [Building and publishing](building.md#a-new-version-of-blood). It shows what it would change, and asks.
- **It needs another Blood:** `bone move` says so before it does anything, and where that one is.
- **0.1.0 and 0.2.0** have no `bone check` and no `bone move` yet. Moving to them runs only the tests, which compile the app for your computer and not for the phones. For the way back use the newer command, whose path is shown.
- **Add-ons** lie in the app and stay as they are. For newer ones run `bone add` again.
- **Updates without a store:** the app that people have takes no update made with another Bone Native. First bring a new version into the stores, see [Updates](updates.md#keep-the-framework-of-each-release).

## From git

If you have Bone Native from git and took the newest state, `bone move here` tries the app with exactly that, and points the app at it. A copy from git can be further than its number says, so `bone move 0.2.0` always takes the release.
