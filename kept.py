"""Leaves an app and ends it, many times: is its text there again? kept.py APP"""
import os, plistlib, re, subprocess, sys, time

ID = subprocess.run(["plutil", "-extract", "CFBundleIdentifier", "raw", sys.argv[1] + "/Info.plist"], capture_output=True, text=True).stdout.strip()


def sim(*w, wait=300):
    return subprocess.run(["xcrun", "simctl", *w], capture_output=True, text=True, errors="replace", timeout=wait).stdout


phone = sim("create", "kept", "iPhone 17").strip()
sim("boot", phone)
sim("bootstatus", phone, "-b", wait=900)
time.sleep(60)
sim("install", phone, sys.argv[1])


def kept(want=0):
    """How many letters the app's own settings file has, and 0 when there is no text. iOS writes the file a moment later, so it waits for `want`."""
    home = sim("get_app_container", phone, ID, "data").strip()
    end = time.time() + (10 if want else 0)
    while True:
        try:
            with open(f"{home}/Library/Preferences/{ID}.plist", "rb") as f:
                text = str(plistlib.load(f).get("bone.kept", ""))
        except (OSError, ValueError, plistlib.InvalidFileException):
            text = ""
        found = re.search(r"flaky 1\n(x+)", text)
        n = len(found[1]) if found else 0
        if n >= want or time.time() > end:
            return n
        time.sleep(0.5)


sim("launch", phone, ID)
time.sleep(10)
sim("launch", phone, "com.apple.Preferences")
time.sleep(10)
first = kept(1)
print("first", first, flush=True)
if first == 0:
    home = sim("get_app_container", phone, ID, "data").strip()
    print("no text at all:", repr(home), os.listdir(home + "/Library/Preferences") if os.path.isdir(home + "/Library/Preferences") else "no folder")
    print(sim("spawn", phone, "launchctl", "list")[-1500:])
    sys.exit("The measuring or the saving does not work, so the rounds would say nothing.")
sim("terminate", phone, ID)
for load in (0, 8):
    busy = [subprocess.Popen(["yes"], stdout=subprocess.DEVNULL) for _ in range(load)]
    for wait in (1, 3, 6):
        lost, begun = [], 0
        for n in range(15):
            before = kept()
            sim("terminate", phone, "com.apple.Preferences")
            sim("launch", phone, ID)
            time.sleep(5)
            sim("launch", phone, "com.apple.Preferences")
            time.sleep(wait)
            sim("terminate", phone, ID)
            after = kept(before + 1)
            if after == before:
                lost.append(n)
            elif after != before + 1:
                begun += 1
                print("odd", n, before, after, flush=True)
        print("RESULT", "busy" if load else "calm", "ended after", wait, "s: not kept", len(lost), "of 15", lost, "| began anew", begun, "| load", os.getloadavg()[0], flush=True)
    for b in busy:
        b.kill()
