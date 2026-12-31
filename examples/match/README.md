# How close is the preview to a phone?

Thirteen still pages: letters, paragraphs, buttons, fields, controls, days, a calendar, a list, cards, tabs, a sheet, a dark page and one with large letters. [`tools/match.py`](../../tools/match.py) opens each on a phone and in `bone dev --browser`, asks both where
every text and every control stands and how many lines a text takes, takes a picture, and gives a number for each page. The formula is at the top of that file.

```sh
python tools/match.py browser before --phone iphone-17     # the preview alone, without any phone
python tools/match.py compare before after                 # two states of the preview, before and after a change of it
gh workflow run match.yml                                  # the real thing, on GitHub's simulator and emulator
```

With a simulator or an emulator that runs on your computer:

```sh
python tools/match.py build android
python tools/match.py phone android build/match/android
python tools/match.py browser build/match/browser --like build/match/android
python tools/match.py compare build/match/android build/match/browser
```

Then open `build/match/score/index.html`.

## What to know about the numbers

- A Mac has Apple's own letters, and other computers do not. So the workflow compares the iPhone twice, with the preview on a Mac and on Linux.
- A simulator draws as the phone does, but it is no phone.
- Most texts take one line on any computer. The column `long` counts only those that take more.
- Nothing is adjusted: when something near the top is a few points higher, all below it stands wrong too, and `frames` says so. `sizes` tells the two cases apart.

## A page more

Add its name to `PAGES` in `app.blood` and a function that draws it. Nothing in it may move, ask the internet or read the clock.

`measure.txt` is what tells the places on a phone. It takes the place of `bone/look_in.blood` while the tool builds this app, and no other app has it. Built without the tool, the app shows its pages and measures nothing.
