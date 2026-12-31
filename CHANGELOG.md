# Changes

## 0.3.0 - 1 January 2027

See your app on many phones without having one, begin with one command, and what comes after the app is finished. Needs Blood 0.0.28.

- **`bone dev --browser` shows many phones side by side:** 24 models with their own sizes, edges and corners. One is large enough to read, and a click makes another one large. Compare phones, light and dark, text sizes, languages, or upright and turned. What you do on one phone happens on all, and a save changes all of them.
- **Can it work on that phone?** `bone check` compiles the app for both phones, without a Mac or the Android SDK, and compares what it uses with what each of 24 models has. The button Check in the browser also presses through the whole app on each phone, and says where it stops, what is cut off and what cannot be reached.
- **The preview looks like the phones:** letters as wide as the iPhone's, Android's own font, and switches, sliders, wheels, calendars, questions, menus and a keyboard drawn after the real ones. `tools/match.py` and the workflow Match compare 13 pages with a real simulator and emulator: 91 of 100 for an iPhone 17, 90 for a Pixel.
- **One command to begin:** it fetches Blood, Clang and what a test needs into one folder that can be deleted, without an administrator. `bone setup` adds what is missing later, with `--android` also what builds Android apps.
- **Four starters:** `bone new --starter list`, `signin`, `tabs` or `shop`, each with sample data, light and dark, and tests.
- **Building without a Mac:** a new app has a workflow with which GitHub builds it for Android and the iPhone simulator, and sends it to TestFlight when you start that by hand. `bone github` brings it to older apps.
- **Into the stores:** `bone publish` says what would stop the app in the App Store or in Google Play, and what to do about it. `bone publish ios` and `bone publish android` build it and send it to a test there, after a question. Sending it to review stays your own click. Tried against a stand-in for Google, not yet with a real account.
- **Pictures for the stores:** `bone publish pictures` makes them from the browser preview, in the sizes of Apple and Google, in every language of the app, with a headline if you like.
- **New versions, and back:** `bone move` shows what a newer Bone Native changes for your app, tries the app with it, and only then takes it there. `bone move back` returns.
- **Crash reports from all users:** an app with `BoneCrashURL` sends what stopped it at the next start, to your own address. Off without it. `bone crashes` receives them and puts the same fault in one line, by version and phone. The part on the phone is only compiled so far.
- **Clearer messages:** `bone dev`, `bone check` and `bone test` say in plain words how to mend the mistakes that beginners make most.
- **`bone slow`** says what makes an app slow, page by page, without a phone.
- **A web site** with the guide, a search, and examples that run in the browser, built by `tools/site.py`. Questions go to GitHub Discussions.

- `v.label_of` names a switch or a slider for a screen reader.

**Mended**
- The preview made large letters larger twice, and an app could not empty a field in it.

## 0.2.0 - 31 December 2026

The parts that other mobile frameworks have and 0.1.0 lacked, as a small core and twelve kits that an app takes only when it needs them. Needs Blood 0.0.28.

A test app went through most of it by itself. On an Android emulator all 278 checks passed. On an iPhone simulator 269 of 270 passed in each of the last two runs; a different one failed each time and passed in the other run, see "Known problems" in the README. 16 and 26 were left out, because they need a person, an account, a real phone, or something that our test tools cannot do. We have not tried this version on a real phone. @riixly runs a music player made with a copy of Bone Native on a Pixel 10.

**Only compiled so far:** signing in, filling in passwords, own server keys and Bone Player. Nobody has yet put a widget on a home screen, asked Siri, or used Bluetooth, tags, health data or the proof of a genuine app with real devices.

**If your app takes updates without a store:** one made with 0.1.0 takes no update made with 0.2.0. Bring a new version into the stores first.

**Security: please update**
- **Web pages, Android, also in 0.1.0:** a frame inside a page shown with `v.web`, such as an advertisement, could speak to the app as if it were the page. Now only the page itself can. It matters when your app shows pages with content of others and acts on what they say.
- **Chosen photos and files, Android, also in 0.1.0:** a false gallery or file app could answer with the address of a private file of your app, which then took it for the chosen photo.
- **Names of chosen files, both phones, also in 0.1.0:** `file:picked/../..` led out of the folder. It matters only when an app passes on such a name from outside.
- **Only in builds from `main` since 30 December, Android:** cookies of `bank.com` also went to `evilbank.com`; an app that shares a file could name one of your app's own; a page with `v.hide_page` could be photographed after Android had made it anew.

**Lost work, also in 0.1.0**
- A row that was swiped most of the way did its `full` action, such as Delete, when a call or a scrolling list took the finger. Now it goes back.
- iPhone: the text of `v.keep_state` is written when the person begins to leave, and before the app sleeps. What is new can still be lost when the app is ended without a warning.

**Changed**
- `max_length` of a field had no effect on either phone. Now it counts, and waits until a word of Chinese, Japanese or Korean is finished.
- A review of all new code found and mended some ninety faults before this release, most of them in parts that 0.1.0 did not have.

**New**

- **Updates by themselves, on Android:** `BoneUpdateAuto` of `true` in `Info.plist` lets an Android app ask when it starts, ask again when the person comes back, and ask again every fifteen minutes while it is in front. Without that key, and on the iPhone, only `v.updates` asks, as before. By @riixly. The usual `quiet` starts into an update at the next cold start, or when the app has been out of sight for ten minutes and nothing plays or records. `BoneUpdateWhen` of `now` starts at once when the update is here within three seconds. A development build does not ask by itself.
- **Strips from the right:** with `v.rtl`, `v.strip` begins at its right end and stops at its places from there. Tried only in tests on a PC.
- **A cross for screen readers:** the cross of `clear_button` is also an action of TalkBack, which cannot reach the cross itself. Only compiled.
- **The phone's own bars:** `system: true` lets an iPhone draw a page's header, the tabs and sheets, with glass from iOS 26 on. Android takes the colors that the person chose. `v.glass` is glass for a button of your own.
- **Pictures that fly:** `v.fly` takes a picture or box to its place on the next page and back, also under the finger on an iPhone.
- **Views of others:** `v.own_view` puts a view that an add-on made into the layout, in Blood or in Swift and Java.
- **Phones that fold:** `v.side_by_side` keeps clear of the fold, `v.at_fold` uses both halves, `v.phone_fold` says where it is.
- **A screen inside another app:** `bone library` makes an `.xcframework` or an `.aar` of an app, for one that is written in Swift or Kotlin.
- **Drawing:** `v.sketch` is a canvas for charts and signatures, `v.shade` runs a small shader.
- **Movements that the phone does alone:** `v.glide`, and views tied to a finger or the keyboard.
- **Keys, mouse, pencil:** shortcuts, a pencil with pressure and tilt, hovering, wheel and right click.
- **Films:** subtitles from WebVTT, and a small window above other apps.
- **Between apps:** the menu on the app's icon, things shared by other apps, dragging from app to app.
- **Maps:** areas, circles, own pictures, joined pins, fitting all pins, news of the part that is seen.
- **Kits:** contacts, calendar, motion, speech, widgets with Live Activities, Bluetooth low energy, areas while the app is closed, NFC tags, shortcuts for Siri, health data, and a proof for your server that the app is genuine. They are add-ons that we make ourselves, in `kits`. An app without them carries nothing of them.
- **For developers:** `bone dev --browser` shows your app in a phone frame in the browser. `bone play` shows a code with which Bone Player runs your app without installing it. `bone build` says how long it took and what is large in the app.
- **Fixed:** updates of apps outside the framework's folder now have the fingerprint of their app, and the numbers of a screen reader's helpers on Android no longer lie where other parts keep theirs.
- **Kit `receive`:** a share extension for the iPhone, so that texts, links, pictures and files from other apps reach `v.on_shared` there too. Its sheet is written in Blood.
- **Backups:** `BoneNoBackup` in `Info.plist` keeps an app's data out of them.
- **For contributors:** `docs/architecture.md`, a check that stops the build when a number is used twice, and `examples/check`, an app that tries the calls and views on a phone by itself.
- **Fixed:** TalkBack called a round choice a checkbox in some apps.
- **A mistake in the app's code ends the app** on both phones, with the reason in the phone's log. Before, an app without `v.on_crash` stayed on the screen and heard nothing any more. `bone dev` shows the reason and takes the next code, and a screen inside another app closes after it told the other app.
- **Fixed:** news that came while the app was at work was lost. So `v.focused` and `v.on_keyboard` missed `cmds.focus` and `autofocus`.
- **Fixed:** `v.status_bar` and `cmds.log` did nothing on the iPhone.
- **Unknown calls:** a `cmds.call` that no phone knows makes a test fail, and `bone dev` writes it into the phone's log.
- **Languages:** a text file for each in the folder `words`, with values by name and the plurals that each language has. The app begins in the person's own language, and remembers another choice. Mistakes in the files are found when building.
- **A theme:** `v.theme` gives the whole app its colors for light and dark, corners, distances and kinds of text. The ready-made parts use it. `v.push_button` is a button in its look.
- **Menus:** `v.menu` on a button and `v.hold_menu` on a long press show the phone's own menus, with icons, ticks, groups, menus inside, red lines and lines that are off. `cmds.action_sheet` asks from below.
- **Choices:** `v.checkbox`, `v.choices` for round ones of which one counts, and `v.dropdown`. Screen readers say each as what it is.
- **Short messages and hints:** `v.toast` at the bottom, with an action, and `v.tip` beside a button. Screen readers say both.
- **Sheets:** as high as their content with `fit`, or with several `stops` between which the person drags them; without the small line, and with `open_behind` beside a page that stays usable.
- **Pages:** `v.header_search` puts a search field into the header, `v.hide_status_bar` and `v.lock_direction` count for one page, and `bone.link_pages` finds the pages of a link in a small table.
- **Cards and forms:** `v.card`, `v.divider`, `v.chip`, `v.list_row`, `v.fold` and `v.table`; `v.form_field` with `bone.check` shows what is wrong at the field, and `v.suggest_field` offers texts while typing.
- **Drawer, two pages, colors:** `v.drawer` from the side, `v.side_by_side` for wide screens, and `v.color_picker`.
- **From the right:** page changes, the swipe back on the iPhone and the buttons of `v.swipe_row` turn with `v.rtl`. In such an app the two lists of `v.swipe_row` now change sides.
- **Icons by name:** 95 line icons such as `bone.ICON_TRASH`, with `v.icon` and `v.icon_button`. Only those that an app names are in it.
- **Icons:** one `icon.png` is enough for both phones, and Android cuts it into its own shape. Own layers, icons in one color, and dark and tinted ones for the iPhone are possible.
- **Start screen:** a background for light and dark, and a logo, with keys in `Info.plist`.
- **A guide** in `docs/guide`, which begins with a first app, and an `AGENTS.md` for coding agents in each new app.
- **Fixed:** `bone new` stopped with the Python 3.9 that Apple ships.
- **A database:** `cmds.db_open`, `db_run`, `db_all`, `db_query`. It is the SQLite that both phones have in them. Tables change from version to version in steps, values are never put into the text of a statement, and several changes can be one.
- **Files:** write, read, add to, list, rename, copy, delete and share files of the app's own, off the main thread. A half-written file never stays.
- **Sending and loading:** `cmds.transfer` sends files, forms and bytes and loads into a file, with progress both ways, and can be stopped. The size of a file does not matter to the phone's memory.
- **Crash reports:** with `v.on_crash` an app hears at its next start what ended it. Nothing is sent by itself, and no text that the person typed is in it.
- **Add-ons:** `bone add` brings features of the phone that others made, in Blood alone or with Swift, Objective-C, Java or Kotlin. It shows what an add-on wants before it takes it, and a build stops when one was changed.
- **Signing in:** with Google, with any server that speaks OAuth, and with Apple. On Android Apple needs a server of yours.
- **The screen:** several buttons in a page's header, progress as a bar or a ring, text that can be marked, larger areas to press, filling in passwords and codes, a cross that empties a field.
- **Screen readers:** hints, values, off, open and closed.
- **Leaving and coming back:** `v.on_leave` and `v.on_return`.
- **Fixed:** every Android app had version 0.1 and the number 1. Now both come from `Info.plist`, so that Android takes an update.
- **Boxes:** `v.gradient` with many colors, also round, several shadows and shadows inside with `v.shadows`, dashed and dotted borders, `v.turned` in depth, slanted and around any point, `v.mask` and `v.mixed`. A picture can be grey, lighter or stronger.
- **Taps:** `v.on_double_press` lives together with a single tap and a long press, and `v.ripple` shows Android's ripple.
- **Fields:** `v.on_marked` and `cmds.mark` read and set the cursor, `v.on_keyboard` tells who has the keyboard, and `v.key_bar` stands above it.
- **Texts:** `v.fitting` shrinks a line until it fits, `caps` in a style writes capital letters, `v.linked` finds addresses, phone numbers and days, and `v.most_letters` limits how far large text goes.
- **Blur behind a view:** `v.blur_behind`. Android from version 12 on, and a plain color before that.
- **Coming and going:** `v.comes` and `v.goes` fade, slide or grow a view in and out, and its neighbours slide into the free place.
- **`cmds.animate()` and `cmds.animate_bouncy()` had no effect on the phones** and now do what the guide says. `cmds.animate_for` takes a time.
- **Curves:** a `Motion` can be a curve with a length of time, or a spring that never swings past its target.
- **Screen readers:** the roles tab, slider, search and alert, own actions, `v.on_adjust`, the reading order, parts that are left out, and the language of a text. `v.env` says whether a screen reader, bold text, more contrast or less transparency is on.
- **Less motion on Android:** `v.env.reduce_motion` was always false there. It now follows the phone's setting for animations.
- **Pictures:** news when they are loaded or failed, stand-ins, fading in, blur, icons in one color, moving GIFs, and loading ahead.
- **Rows with keys:** `v.list_by`, `feed_by` and `sort_list_by` know each row by a key of the app's. A row that goes, comes or moves leaves the others with their views and what is typed in them.
- **Lists open lighter:** first only the rows on the screen, the others a moment later. A quick scroll prepares more rows in its direction, before they are missing.
- **Fixed:** on Android a strip ended at its last view and forgot the space behind it, and a list that was moved while it glided jumped back. After Android made the page anew, lists stay where they were.
- **Chats:** `v.chat` opens at its end, follows new rows only while the person is there, and lets older rows come in above without a jump. `v.on_near_top` and `v.on_near_end` say when it is time to load more.
- **Grids:** `v.grid` with a number of columns or a least width, and `v.mosaic` for things of different heights. Only what is near the screen exists.
- **Headings that stay:** `v.sections` keeps the heading of the section that is read at the top. The phone moves it by itself, so it never lags behind.
- **Sideways lists and swiped pages:** `v.row_list` draws only what is seen. `v.pages` shows one page at a time, tells which one, and goes to the one you set.
- **Fixed:** `paging`, `snap` and `fast` of a strip did nothing on either phone. Now they do.
- **Where a page is scrolled:** `v.on_scroll` and `v.on_rows` tell the place and the rows that are seen, no more often than you ask. `v.rows_ahead` gives the rows that come next.
- **Going to a place:** `cmds.glide_to_row`, `glide_to_end`, `scroll_at_once` and `scroll_across`. `scroll_to_row` now knows all lists and grids.
- **Zoom:** `v.zoom` makes a photo or anything else larger with two fingers or a double tap and moves it, with limits, also inside `v.pages`.
- **Headers that shrink or fade:** `v.shrink_header`, and `v.with_scroll` for any view that follows a page.
- **Google Play:** `bone build android --bundle` makes a signed `.aab` with the same content as the `.apk`. The password of a key is no longer in the list of running programs, and a wrong path in `BONE_KEY` stops the build.
- **Apple's privacy file:** the build writes `PrivacyInfo.xcprivacy` from the calls that are left in the finished app, and from `BoneCollects` in `Info.plist` for the data that an app takes. Add-ons bring their own.
- **Android builds on Windows,** in Git's own bash and without WSL or `zip`. Tried on GitHub's Windows machine. `bone doctor` finds the SDK, the NDK, a JDK, Clang and Blood in their usual places.
- **Fixed:** every Android app was put through the steps for Google's libraries, also one without any.
- **Names for automatic tests:** `v.test_name` and `v.test_name_of`, which screen readers do not say.
- **Your own tests** can open links, leave the app and come back, set the clock and the time zone, enlarge the letters and read what a screen reader says.
- **An inspector:** `bone dev` shows the address of a page with the views, sizes, styles, the state, messages, requests, memory, and how long each drawing took. Only in development builds.
- **Recording:** `t` in `bone dev` records what you do, and `bone replay` makes a test of it. What is typed stays out unless you ask for it, passwords always.
- **A real iPhone in `bone dev`** gets new code as a module and need not be installed again each time. The app then begins anew with what `v.keep_state` kept.
- **`bone dev` builds less:** nothing for comments and tests, once for several Android phones, and packages are looked up only when one of them changed.
- **A new Blood:** `bone upgrade` shows which version is wanted, and corrects names that became others after a yes.
- **What is allowed:** `cmds.allow_look`, `allow_ask` and `open_settings` for the camera, the place and notifications.
- **Transfers that go on without the app:** `background: true` in `bone.Transfer`, also only on Wi-Fi, with the rest of a broken download instead of all of it. It needs `BoneBackground` in `Info.plist`.
- **Is there internet:** `v.on_net` hears whether, over Wi-Fi or mobile data, whether it costs something, and every change. It needs `BoneOnline` in `Info.plist`.
- **Sound files:** `cmds.play_files` plays a list from the app, its files or the internet, with place, speed, volume and again, and `cmds.play_short` several short ones at once. With `BoneAudio` in `Info.plist` it goes on with the screen off, with picture and buttons on the lock screen.
- **Recording:** `cmds.record_start` records from the microphone into a file, with breaks, how loud it is, and a time after which it stops. It needs `BoneMic` in `Info.plist`. `cmds.allow_ask(.Microphone)` asks before.
- **A refresh while the app is closed:** `cmds.refresh_every` has the phone load an address into a file now and then. It needs `BoneRefresh` in `Info.plist`. The code of the app does not run for it, and nobody promises when it comes.
- **Code while the app is closed:** a function `away` in the app may run after `cmds.refresh_every` has loaded a file, and save something or show a notification.
- **Heavy work beside the page:** a function `work` in the app, asked with `v.work` or `cmds.work`. It can be stopped, and a fault in it does not end the app.
- **Parts that are drawn only when they change:** `v.keep_drawn` takes over what was drawn before while a value is the same.
- **WebSockets:** they send and hear bytes, and `again: true` opens a broken line again by itself, with growing pauses that have some chance in them.
- **Cookies:** `cmds.cookies_look`, `cookie_set` and `cookies_clear`. With one of them Android keeps cookies too, also after the app was closed.
- **Only the keys of your server:** `BonePins` in `Info.plist` lets the app trust only certain public keys. It wants a spare key, and the guide says what can go wrong.
- **Hashes and encryption:** `bone.sha256`, `bone.hmac_sha256`, random bytes from the phone, and `cmds.seal` with `bone.open_sealed` (AES-256-GCM), which takes a fresh nonce by itself.
- **Dates, numbers and money:** `v.date_text`, `time_text`, `ago_text`, `number_text`, `percent_text` and `money_text` write them as the person does, `cmds.read_number` and `read_money` read them back, and `v.sort_names` and `find_names` go by the language. Money is counted in whole coins.
- **Mail, messages, paper and reviews:** `cmds.write_mail`, `write_sms`, `print_text`, `print_picture`, `print_pdf`, `ask_review` and `open_store`. On Android `ask_review` opens the store's page.
- **Notifications:** `cmds.notice` plans them for chosen days of the week, with a picture, buttons and an answer that is typed in the notification. `notice_plans` lists those to come, `notice_channel` makes Android's channels, `notice_badge` sets the number on the iPhone's icon.
- **Photos:** `cmds.photo_edit` cuts, turns, mirrors and shrinks a photo and writes JPEG or PNG, without the place it was taken unless asked. `save_photo` and `save_film` put files into the phone's library, `photo_list` and `photo_get` read it for apps that switch that on.
- **Battery and phone:** `cmds.battery_now`, `battery_follow`, `brightness_now` and `device_facts`, with nothing that follows a person.
- **Addresses:** `cmds.find_address` gives the place of an address, `address_at` the address of a place.
- **Screenshots:** `v.hide_page` keeps a page out of recordings and the app switcher, and on Android out of screenshots. `v.on_screenshot` hears of them.
- **Tracking:** `cmds.track_ask` asks Apple's question, `track_look` only looks.

## 0.1.0 - 27 December 2026

The first release. Real iPhone and Android apps in Blood: one file, the phone's own views, no Java, Kotlin or JavaScript file. Needs Blood 0.0.24.

New since the first look at Bone Native on 25 December:

**Updates without a store**
- `v.updates` and `bone update`: an app loads a new version of its own code, checks its signature and starts anew into it. Any web server will do.
- When an update breaks, the app goes on with the last good one by itself.
- An update cannot bring new phone features, permissions, pictures of the app's folder or live sound, and it runs a little slower than the version from the store.

**Pictures**
- They are decoded at the size they are shown, and kept in memory and on disk, each with a limit. A list of 60 large photos, scrolled there and back, went from 184 to 72 MB on a simulated Android phone, and to 53 MB
  in a last single check with exact sizes.

**The internet**
- Requests can be cancelled, have a time limit and say why they failed. WebSockets with `cmds.sock_open`.

**The screen**
- Pages that run from right to left with `v.rtl`, and an app that opens where it was with `v.keep_state`.
- Letters with a gradient, an outline or a glow, numbers that roll, titles that arrive, small sounds, and four usual kinds of text.
- Gestures, tabs, date pickers, camera, video, web pages, maps, location, purchases, notifications and links.

**Speed**
- 5,000 views in reverse order: 0.5 ms instead of 58 to 79, on a PC.
- The first drawing of 100 rows on Android asks for 87 classes instead of 500.

**Tools**
- One command: `bone new`, `dev`, `test`, `build`, `update`, `doctor` and `version`.
- The tools run with the Python that Apple ships.

**Know before you start**
- It has run on one real iPhone with one app, and on no real Android phone. No app made with it had been through App Store review then; [Dozewave](https://apps.apple.com/us/app/dozewave/id6852057073) has since.
- What an app may write can still change between versions.
