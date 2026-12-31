# Into the stores

```sh
bone publish                 # is the app ready? Looks at everything, sends nothing
bone publish pictures        # pictures for both stores, from the browser preview
bone publish ios             # on a Mac: builds it, and sends it to TestFlight
bone publish android         # builds it, and sends it to the internal test of Google Play
```

The last two show what goes out and ask first. `--yes` answers for a script. They reach **tests only**. Sending the app to review, and releasing it, is your own click in App Store Connect and in the Play Console.

**How far this has been tried:** the check and the pictures on Windows. The sending to Google Play only against a small stand-in for Google on the same computer, never with a real account. `bone publish ios` has not run yet; the script behind it, `tools/testflight.sh`, is older and was used before. If something stops, please tell us where.

## Is it ready?

`bone publish` compiles the app for both phones and looks at what stores refuse:

| | |
|---|---|
| `STOP` | a store would refuse the app, or nobody but you could use it. The line below says what to do |
| `look` | may be right, and only you know. For example a sentence of a permission that says little |
| `later` | only missing on this computer, such as a key |
| `ok` | nothing to do |

It looks at the icon, the name, the id, version and build number, the sentences with which the iPhone asks for the camera and others, Apple's privacy file, the languages, keys and addresses of your own network that were left in the app, the size, the files for signing, and everything that `bone check` says.

It ends with 1 when there is a `STOP`, so a script can use it. `--json` gives one line for programs, and `--quick` leaves the compiling out.

What it cannot see: both stores also want the address of a page about privacy, a description, an age rating and answers about data. You write those there.

After each upload the app has a file `bone.sent` with the last version and number. Keep it in the app's git: `bone publish` then says when you forgot to raise `CFBundleVersion`.

## TestFlight

You need a Mac, an Apple developer account, an entry for the app in App Store Connect, and an API key from there with the role Admin. The key lies in `~/.appstoreconnect/private_keys/AuthKey_ID.p8`.

```sh
export TEAM=.. ASC_KEY_ID=.. ASC_ISSUER_ID=..
bone publish ios
```

Without a Mac, one of GitHub's can do this: see [Without a Mac](without-a-mac.md).

## The internal test of Google Play

Once, by hand:

1. Make the app in the Play Console, and put your first bundle in there yourself: `bone build android --bundle`. Google learns the app's id and your key from it.
2. In [Google Cloud](https://console.cloud.google.com/iam-admin/serviceaccounts) make a service account, and for it a key as JSON. Switch on the Google Play Android Developer API there.
3. In the Play Console, under Users and permissions, invite the address of that account. It needs the right to release to testing tracks for this app, and no other.
4. Name your testers under Testing, Internal testing.

Then:

```sh
read -s BONE_KEY_PASS; export BONE_KEY_PASS
export BONE_KEY=my.keystore BONE_PLAY_KEY=account.json
bone publish android
```

- **Keep `account.json` like a password**, and outside the app's folder. `bone publish` stops when a key lies in there.
- Before it builds, it asks Google whether the number of the build is still free.
- An app that was never released takes only drafts. Then the last button is in the Play Console, and the command says so.
- It asks Google to refuse when a review is going on, so that the review is left alone.
- **Changes that Google reviews by itself:** for some apps Google takes no change without looking at it, not even one for the internal test. The command then sends nothing and says so. `--google-may-review` allows it. Look under Publishing overview in the Play Console first: what else waits there may go to review with it.
- It needs no other program for this: Python itself signs the request.

## Pictures

`bone publish pictures` opens the app in Chrome or Edge without a window, and takes pictures in the sizes that the stores ask for, in each language of the app. They are in `build/store-pictures` in the app's folder.

| Store | Size | |
|---|---|---|
| Apple | 1206 x 2622 | iPhone, required |
| Apple | 1320 x 2868 | large iPhone |
| Apple | 2064 x 2752 | iPad, only when `UIDeviceFamily` has a 2. Required then |
| Google | 1080 x 1920 | phones. Google wants 2 to 8 |
| Google | 1620 x 2880 | tablets, with `--tablets` |

These are the sizes of 1 January 2027, from the pages of [Apple](https://developer.apple.com/help/app-store-connect/reference/app-information/screenshot-specifications/) and [Google](https://support.google.com/googleplay/android-developer/answer/9866151).

Without more it takes the first page. A file `store-pictures.txt` beside `app.blood` says which pages, and what stands above them:

```text
look both                       # light, dark or both
paper #DCE8F7                   # around the phone, when there is a headline

picture list
say en Nothing forgotten
say de Nichts vergessen
type "page/new/draft" "Milk"
tap "page/new/add"

picture settings
tap "page/settings"
```

- The names are those of your code, from the outside in, as in [tests](tests.md). `tap`, `type`, `scroll`, `wait` and `back` are the steps. Each picture goes on where the one before it ended, and `anew` begins with a fresh app.
- Without a `say` the app fills the whole picture. Tablet pictures for Google never have a headline, because Google advises against text there that is not in the app.
- `--only apple`, `--look dark` and `--browser FILE` are for a single run.

**They come from the preview and not from a phone.** Everything is where it is on the phone, but the iPhone's letters are those of a free font of the same width, and switches and other controls are drawn after the real ones. A map, a film or the camera is only a box there, and the command says when one is in a picture. Apple wants pictures that show the app in use as it is ([guideline 2.3.3](https://developer.apple.com/help/app-review/guideline-reference/2-3-3-screenshots)), so put them beside a phone or a simulator before you use them.

Not made: Google's wide picture of 1024 by 500, which it requires, and pictures for the iPhone Duo, which Apple wants from April 2027 on for apps built with iOS 27.1 or later.
