# An iPhone app without a Mac

Apple's tools run on Macs only. GitHub lends you one: it builds your app there after each push. You work on Windows or Linux and try the app in the browser, as in [Your first app](first-app.md). This page goes from there to your own iPhone.

| | What you need |
|---|---|
| Writing it, trying it in the browser, testing it | nothing more |
| An app for Android, and one for the iPhone simulator, built by GitHub | an account at [GitHub](https://github.com), free |
| The app on a real iPhone, and later in the App Store | also a membership in the [Apple Developer Program](https://developer.apple.com/programs/), which costs money every year |

GitHub asks nothing for this when your repository is public. A private one has a number of free minutes each month, and a minute on a Mac costs about ten times one on Linux: see [GitHub's prices](https://docs.github.com/billing/concepts/product-billing/github-actions).

## Part one: let GitHub build it

### 1. Put the app on GitHub

A new app has the files for this already: `.github/workflows/build.yml` and `.github/bone.sh`. For an older one, or one inside a repository with other things in it, run `bone github` in its folder.

Easiest is [GitHub Desktop](https://desktop.github.com): "Add local repository", choose the app's folder, let it create the repository there, then "Publish repository". With git in the terminal, in the app's folder, after you have made an empty repository on GitHub:

```sh
git init -b main
git add .
git commit -m "My first app"
git remote add origin https://github.com/YOU/shopping.git
git push -u origin main
```

**You should see** your files on the page of the repository.

### 2. Watch it build

Open the tab **Actions**. **You should see** a run called "Build" with three jobs:

- **check** runs `bone check` and your tests
- **android** builds the app for Android
- **iphone** builds it for the iPhone simulator, on a Mac

Each takes some minutes. When a job turns red, press it: the last lines say why.

### 3. Get the apps

Open the run when it is done. Below are two downloads:

- **android** has an `.apk`. Copy it onto an Android phone and open it there. The phone asks whether it may install from this source. Each run signs with another test key, so remove the old app before you install a newer one.
- **iphone-simulator** is for the simulator on a Mac, for a friend who has one. **It does not run on an iPhone.** For that, go on with part two.

The version of Bone Native is always the one in the app's file `bone.version`, so a new release does not break your app overnight. `bone move` changes it: see [New versions](new-versions.md).

## Part two: onto your iPhone

The way there is TestFlight, Apple's own app for trying out apps. You do these steps once. Everything happens on web pages, on any computer.

### 4. Join the Apple Developer Program

[developer.apple.com/programs](https://developer.apple.com/programs/). It can take a day or more until Apple lets you in.

### 5. Tell Apple the app's id

In [Certificates, Identifiers & Profiles](https://developer.apple.com/account/resources/identifiers/list) choose Identifiers, the plus, "App IDs", "App". Take "Explicit" and write the id that is in your `Info.plist` under `CFBundleIdentifier`. It must be one that nobody else has: use a web address of yours backwards, such as `com.yourname.shopping`, and not `com.example`. Change it in `Info.plist` first if you need to.

### 6. Make an entry for the app

In [App Store Connect](https://appstoreconnect.apple.com/apps) choose the plus, "New App", iOS, a name, and the id from step 5. The name must be free in the whole store. Nothing gets public by this.

### 7. Give the app an icon

Put a picture `icon.png`, 1024 by 1024 and without see-through parts, beside `app.blood`. Apple takes no app without one.

### 8. Make a key for GitHub

With this key GitHub's Mac may sign your app and send it. In App Store Connect open [Users and Access, Integrations, App Store Connect API](https://appstoreconnect.apple.com/access/integrations/api). The first time you have to press "Request Access". Then under "Team Keys" make a new one, with the access **Admin**.

Download the file `AuthKey_....p8`. **Apple gives it to you only once.** Keep it like a password: who has it can do nearly everything with your account at App Store Connect. Never put it into the app's folder.

You need no certificate, no provisioning profile and no certificate request, although many instructions begin with them. Apple keeps the certificate itself and signs with it when such a key asks: they call that [cloud signing](https://developer.apple.com/help/account/certificates/cloud-managed-certificates/). It is the reason why the key has to be an Admin's.

### 9. Give GitHub the four secrets

On the page of your repository: **Settings**, **Secrets and variables**, **Actions**, **New repository secret**. Make these four:

| Name | What goes in | Where it is |
|---|---|---|
| `TEAM` | your Team ID, ten letters and digits | [developer.apple.com/account](https://developer.apple.com/account), under "Membership details" |
| `ASC_KEY_ID` | the Key ID | in the list of keys from step 8, beside the key. Also in the file's name |
| `ASC_ISSUER_ID` | the Issuer ID, a long one with dashes | above that list |
| `ASC_KEY` | the whole text of the `.p8` file, with its first and last line | open the file with Notepad and copy everything |

GitHub shows a secret to nobody afterwards, not even to you. In `build.yml` only the last job names them. It runs when somebody who may write to your repository starts it by hand, and never for a change that a stranger proposes from a copy of it.

### 10. Send it

Tab **Actions**, **Build** on the left, **Run workflow**, tick "Also build for real iPhones and send it to TestFlight", and press the green button.

**You should see** a fourth job, "testflight". It begins when the check is done. At its end it says `sent to TestFlight: build`, and a number.

### 11. Open it on your iPhone

1. After some minutes the build is in App Store Connect, under your app, "TestFlight". If it says "Missing Compliance", answer the question about encryption.
2. There, make a group under "Internal Testing" and add yourself. Internal testers need no review by Apple.
3. Install [TestFlight](https://apps.apple.com/app/testflight/id899247664) from the App Store on your iPhone and sign in with the same Apple account.

**You should see** your app there, with the button "Install".

For each new version push your change, and do step 10 again.

## When it does not work

| It says | Then |
|---|---|
| `These secrets are missing` | a name in step 9 is written in another way, or the secret is in another repository |
| `ASC_KEY is the whole text of the .p8 file` | copy it again, with the lines `-----BEGIN PRIVATE KEY-----` and `-----END PRIVATE KEY-----` |
| `Cloud signing permission error`, or no signing certificate was found | the key is not an Admin's. A key cannot be changed: make a new one and put it into `ASC_KEY` and `ASC_KEY_ID` |
| something about the bundle identifier or that no app was found | the id in `Info.plist` is not the one of steps 5 and 6 |
| the checksum of Bone Native does not fit | run it again. If it stays, tell us, and do not work around it |

## What we have tried

On a Windows PC the four starters went through `bone check` and their tests, and the shop became an `.apk`. `tools/testflight.sh`, which the last job calls, has brought an app into the App Store from a Mac. **The file `build.yml` itself has not run on GitHub yet**, and nobody has gone through part two with it. If a step is different for you, please tell us.
