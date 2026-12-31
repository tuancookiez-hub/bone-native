# After the launch

Your app is on phones that you never see. This is how you hear when it stops there, and what that costs you in the forms of the stores.

The parts without a phone are tested, and the receiver has run on a computer. The whole way, from an app that stops to its report on the computer, was seen on an emulator and a simulator, not yet on a real phone.

## Reports of crashes

One key in `Info.plist`:

```xml
<key>BoneCrashURL</key><string>https://crashes.example.com/</string>
```

After a crash, the app sends a report there at its next start. Without the key nothing is sent, and nothing of this is in your app. Builds of `bone dev` never send.

**In a report:** what stopped, the place in the code as far as it is known, the versions of the app, of Bone Native and of the system, the model of the phone, its language, the time, and the names of the last eight messages, such as `Add Tick*12 Save`.

**Not in it:** what a message carried, what the person typed, a name, or a number by which the phone could be known again.

- At most three go in 24 hours. The others wait on the phone, five at the most, and the same fault only once.
- Without internet a report waits for a later start. Your app does not notice any of it.
- It does not see when the phone itself ended the app, for example for want of memory.
- The text of Blood's own message is in the report. If you stop the app yourself with a text, put nothing of the person into it.

## Ask first

```xml
<key>BoneCrashAsk</key><true/>
```

Now nothing goes before your app has said yes, once:

```blood
cmds.crashes_allow(true)
```

`false` stops it again, and throws away what waits. The phone remembers the choice. A good moment to ask is after a crash, because then it is clear what for: `v.on_crash({ move _ => .Crashed })` tells you. `examples/crashes` has the question, and a switch for later. Without `BoneCrashAsk` reports go until the app says `false`.

In a test, `t.crashed(..)` makes a report, and `t.crashes_sent()` lists what went to the server.

## The other end

```
bone crashes serve
```

runs on any computer or server with Python, and needs nothing else. It keeps each report as a file in the folder `crashes`, and writes a secret for reading them into `crashes/secret`. Take the files `tools/crashes.py` and `tools/doctor.py` to a server that has no Bone Native, and run `python -c "import crashes; crashes.main(['serve'], None)"` beside them.

Phones send only over https. So put a web server with a certificate in front, and add `--proxy`, so that the limit for one address counts phones and not your web server. With Caddy that is all:

```
crashes.example.com {
    reverse_proxy 127.0.0.1:8378
}
```

A report may have 32 KB. From one address it takes 20 in an hour, from all 2000, and it keeps 20000. When it is full it takes no more, and the phones keep theirs: delete files in `crashes/reports`, and start it again. Anybody can send something to an open address, so a report is a hint and no proof.

## Reading them

Put the secret into `BONE_CRASH_SECRET`, or name a file with `--secret`. In the folder of your app:

```
$ bone crashes
  N  times versions phones  first       last        what
  1     41        2      9  2026-12-20  2026-12-31  bounds_check in app.on, app.blood:41
```

One line is one fault, also when its line in the code has moved from version to version. `phones` counts models, not people.

`bone crashes show 1` tells more: the versions, systems and phones, what the person did before, and the lines of your code around the place. `--days 7` leaves out what is older, and `--folder crashes` reads on the computer of the receiver itself.

For a `signal` on an iPhone the report has only numbers. The names are in `NAME.app.dSYM` beside the app, and fit only the same build: **keep it for each version that you publish**, and name it with `--symbols`. Such faults are counted for each version by itself.

## What to tell the stores

```
python tools/privacy.py answers APP
```

writes the answers for your app. With `BoneCrashURL` they are:

| | |
|---|---|
| App Store | Diagnostics, Crash Data. For App Functionality. Not linked to the person, not used for tracking |
| Google Play | App info and performance: Crash logs, Diagnostics. Collected, sent encrypted, for App functionality. The person may choose, if your app asks or has a switch |

The iPhone's own file about privacy gets its line by itself. Name the reports in your privacy policy too: what is in them, where they go, and how long you keep them. The receiver writes no addresses of phones down, but the web server in front of it may: switch that off there. What your own code sends comes on top, and only you know it. The stores change their forms, so read the question before you answer.
